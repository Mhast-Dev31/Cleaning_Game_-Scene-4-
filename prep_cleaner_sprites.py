"""Auto background removal, bristle-safe alpha refinement, and 16:9 backdrop prep.

Reads the 5-person cleaner squad photos configured in ``SPRITE_SOURCES``, removes
the wall/floor background cleanly with ``rembg``, reinforces thin walis tambo broom
bristles via ``MaxFilter(3)`` blended over a soft-blurred alpha mask, crops via
``getbbox()`` with an 8 px transparent safety margin, and saves transparent PNGs
into ``assets/``.

Also prepares ``assets/bg_lab.png`` (1280x720) from ``raw_photos/bg_scene4.jpg`` (or
``assets/bg_scene4.jpg``) using a left/top-anchored ``16:9`` crop.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageChops, ImageFilter, ImageOps

# Swap source photos here to customize which raw image maps to each sprite asset.
SPRITE_SOURCES: Dict[str, str] = {
    "cleaners_idle.png": "raw_photos/clean 3.jpg",
    "cleaners_sweep.png": "raw_photos/clean 1.jpg",
    "cleaners_victory.png": "raw_photos/clean 2.jpg",
}

SPRITE_DESCRIPTIONS: Dict[str, str] = {
    "cleaners_idle.png": "upright alert squad pose with brooms, dustpans, and center trash bin",
    "cleaners_sweep.png": "dynamic angled broom-sweeping pose",
    "cleaners_victory.png": "celebratory raised-broom victory pose",
}

BG_SOURCE_CANDIDATES: Tuple[str, ...] = (
    "raw_photos/bg_scene4.jpg",
    "assets/bg_scene4.jpg",
)
BG_OUTPUT_NAME = "bg_lab.png"
BG_TARGET_SIZE: Tuple[int, int] = (1280, 720)
BG_CROP_WIDTH_FRACTION = 0.85

SAFETY_MARGIN_PX = 8


def crop_and_resize_lab_background(
    image: Image.Image,
    target_size: Tuple[int, int] = BG_TARGET_SIZE,
    width_fraction: float = BG_CROP_WIDTH_FRACTION,
) -> Tuple[Image.Image, Tuple[int, int, int, int]]:
    """Crop a lab photo to 16:9 anchored at (0, 0) and resize smoothly to 1280x720."""
    rgb = ImageOps.exif_transpose(image).convert("RGB")
    w, h = rgb.size
    target_w, target_h = target_size
    target_ratio = target_w / float(target_h)

    crop_w = max(16, min(w, int(w * width_fraction)))
    # Align to 16 px step when possible so crop_w : crop_h is exact 16:9
    if crop_w >= 160:
        crop_w = (crop_w // 16) * 16
        crop_h = (crop_w * 9) // 16
    else:
        crop_h = int(round(crop_w / target_ratio))

    if crop_h > h:
        crop_h = h
        crop_w = min(w, int(round(crop_h * target_ratio)))

    crop_box = (0, 0, crop_w, crop_h)
    cropped = rgb.crop(crop_box)
    resized = cropped.resize(target_size, Image.Resampling.LANCZOS)
    return resized, crop_box


def process_lab_background(base_dir: Path) -> Optional[Path]:
    """Find bg_scene4.jpg, crop 16:9 from (0, 0), resize to 1280x720, save bg_lab.png."""
    assets_dir = base_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    dst_path = assets_dir / BG_OUTPUT_NAME

    src_path: Optional[Path] = None
    for rel in BG_SOURCE_CANDIDATES:
        candidate = base_dir / rel
        if candidate.is_file():
            src_path = candidate
            break

    if src_path is None:
        print(
            "[SKIP] Missing background photo "
            f"(checked {', '.join(str(base_dir / p) for p in BG_SOURCE_CANDIDATES)})."
        )
        return None

    print(f"[WORK] Processing lab backdrop '{src_path}' -> '{dst_path.name}'...")
    with Image.open(src_path) as opened:
        orig_w, orig_h = opened.size
        prepared, crop_box = crop_and_resize_lab_background(opened)

    prepared.save(dst_path, format="PNG")
    print(
        f"[OK]   Saved '{dst_path}' "
        f"(raw {orig_w}x{orig_h} -> crop {crop_box} -> {BG_TARGET_SIZE[0]}x{BG_TARGET_SIZE[1]} RGB)"
    )
    return dst_path


def remove_background_preserve_details(
    image: Image.Image,
    session: object,
    remove_fn: Callable[..., Image.Image],
    use_alpha_matting: bool = False,
) -> Image.Image:
    """Run rembg without aggressive trimap erosion so thin broom bristles survive."""
    if use_alpha_matting:
        try:
            return remove_fn(
                image,
                session=session,
                alpha_matting=True,
                alpha_matting_foreground_threshold=220,
                alpha_matting_background_threshold=12,
                alpha_matting_erode_size=1,
            )
        except (ValueError, RuntimeError) as exc:
            print(f"  [WARN] Alpha matting fallback ({exc}); using raw mask.")

    return remove_fn(image, session=session, alpha_matting=False)


def bristle_safe_alpha_crop(
    image: Image.Image,
    alpha_floor: int = 8,
    margin_px: int = SAFETY_MARGIN_PX,
) -> Image.Image:
    """Reinforce thin bristle alpha edges via MaxFilter(3) and crop with an 8 px margin."""
    rgba = image.convert("RGBA")
    orig_alpha = rgba.getchannel("A")

    # Dilate non-transparent edges gently (MaxFilter(3) on a softly blurred mask
    # blended with the original alpha) so thin walis tambo bristles aren't clipped.
    soft_mask = orig_alpha.filter(ImageFilter.GaussianBlur(radius=1.0))
    dilated_mask = soft_mask.filter(ImageFilter.MaxFilter(size=3))
    blended = Image.blend(orig_alpha, dilated_mask, alpha=0.65)
    reinforced_alpha = ImageChops.lighter(orig_alpha, blended)

    # Clear ultra-faint haze specks while keeping semi-transparent broom tips.
    cleaned_alpha = reinforced_alpha.point(lambda a: a if a >= alpha_floor else 0)
    rgba.putalpha(cleaned_alpha)

    bbox = cleaned_alpha.getbbox()
    if bbox is None:
        return rgba

    left, top, right, bottom = bbox
    w, h = rgba.size
    crop_box = (
        max(0, left - margin_px),
        max(0, top - margin_px),
        min(w, right + margin_px),
        min(h, bottom + margin_px),
    )
    cropped = rgba.crop(crop_box)

    # Guarantee full 8 px transparent safety margin even when bristles reach photo edges.
    pad_left = max(0, margin_px - left)
    pad_top = max(0, margin_px - top)
    pad_right = max(0, margin_px - (w - right))
    pad_bottom = max(0, margin_px - (h - bottom))
    if pad_left or pad_top or pad_right or pad_bottom:
        cropped = ImageOps.expand(
            cropped,
            border=(pad_left, pad_top, pad_right, pad_bottom),
            fill=(0, 0, 0, 0),
        )
    return cropped


def _load_rembg_session(
    new_session_fn: Callable[[str], object],
    model_name: str,
) -> Tuple[object, str]:
    try:
        return new_session_fn(model_name), model_name
    except Exception as exc:
        if model_name != "u2net":
            print(f"  [WARN] Could not load '{model_name}' ({exc}); falling back to 'u2net'.")
            return new_session_fn("u2net"), "u2net"
        raise


def process_sprites(
    base_dir: Path,
    model_name: str = "isnet-general-use",
    use_alpha_matting: bool = False,
) -> int:
    assets_dir = base_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    available_jobs: List[Tuple[Path, Path, str]] = []
    for dst_name, src_rel in SPRITE_SOURCES.items():
        src_path = base_dir / src_rel
        dst_path = assets_dir / dst_name
        desc = SPRITE_DESCRIPTIONS.get(dst_name, dst_name)
        if not src_path.is_file():
            print(
                f"[SKIP] Missing photo '{src_path}' -> '{dst_path.name}' ({desc})."
            )
            continue
        available_jobs.append((src_path, dst_path, desc))

    if not available_jobs:
        print(
            "[DONE] No raw sprite photos found to process. "
            "Check paths in SPRITE_SOURCES and re-run."
        )
        return 0

    from rembg import new_session, remove

    print(f"[INIT] Loading rembg model '{model_name}'...")
    session, active_model = _load_rembg_session(new_session, model_name)
    print(f"[INIT] Active segmentation model: '{active_model}'.")

    processed_count = 0
    for src_path, dst_path, desc in available_jobs:
        print(f"[WORK] Processing '{src_path.name}' -> '{dst_path.name}' ({desc})...")
        with Image.open(src_path) as opened:
            oriented = ImageOps.exif_transpose(opened).convert("RGBA")
        orig_w, orig_h = oriented.size

        cutout = remove_background_preserve_details(
            oriented,
            session=session,
            remove_fn=remove,
            use_alpha_matting=use_alpha_matting,
        )
        cropped = bristle_safe_alpha_crop(cutout, margin_px=SAFETY_MARGIN_PX)
        cropped.save(dst_path, format="PNG")
        crop_w, crop_h = cropped.size
        print(
            f"[OK]   Saved '{dst_path}' "
            f"({orig_w}x{orig_h} -> {crop_w}x{crop_h} RGBA, {SAFETY_MARGIN_PX}px margin)"
        )
        processed_count += 1

    print(
        f"[DONE] Generated {processed_count}/{len(SPRITE_SOURCES)} "
        f"squad sprites in '{assets_dir}'."
    )
    return processed_count


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare Scene 4 cleaner squad sprites and 16:9 lab backdrop."
    )
    parser.add_argument(
        "--model",
        default="isnet-general-use",
        help="rembg model name (default: isnet-general-use; falls back to u2net if unavailable)",
    )
    parser.add_argument(
        "--matting",
        action="store_true",
        help="Enable conservative PyMatting edge refinement (off by default to protect bristles).",
    )
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    process_lab_background(base_dir=base_dir)
    process_sprites(
        base_dir=base_dir,
        model_name=args.model,
        use_alpha_matting=args.matting,
    )


if __name__ == "__main__":
    main()
