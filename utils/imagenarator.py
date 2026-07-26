import os
import re
import textwrap
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from TTS.engine_wrapper import process_text
from utils.console import thread_safe_track as track
from utils.fonts import getheight, getsize

_IMAGE_CACHE_VERSION = 1


def _render_or_restore_image(
    output_path: Path,
    text: str,
    *,
    theme,
    txtclr,
    padding: int,
    transparent: bool,
    font,
    font_path: Path,
    image_size,
) -> bool:
    """Render one story card, reusing an identical cached PNG when possible."""
    font_stat = font_path.stat()
    identity = {
        "version": _IMAGE_CACHE_VERSION,
        "text": text,
        "theme": theme,
        "text_color": txtclr,
        "padding": padding,
        "transparent": transparent,
        "font": [font_path.name, font_stat.st_size, font_stat.st_mtime_ns],
        "image_size": image_size,
        "wrap": 30,
    }
    digest = hashlib.sha256(
        json.dumps(identity, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()
    cache_override = os.getenv("VIDEOMAKER2_IMAGE_CACHE")
    if cache_override:
        cache_root = Path(cache_override)
    else:
        from backend.utils.user_data import resolve_user_data_paths

        cache_root = resolve_user_data_paths().image_cache_dir
    cache_path = cache_root / digest[:2] / f"{digest}.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if cache_path.is_file() and cache_path.stat().st_size > 0:
        temporary = output_path.with_name(f".{output_path.name}.cache.tmp")
        try:
            shutil.copyfile(cache_path, temporary)
            os.replace(temporary, output_path)
            return True
        except OSError:
            temporary.unlink(missing_ok=True)

    image = Image.new("RGBA", image_size, theme)
    draw_multiline_text(image, text, font, txtclr, padding, wrap=30, transparent=transparent)
    image.save(output_path)

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{cache_path.stem}.", suffix=".tmp", dir=cache_path.parent, delete=False
        ) as temporary:
            temporary_name = temporary.name
        shutil.copyfile(output_path, temporary_name)
        os.replace(temporary_name, cache_path)
    except OSError:
        if temporary_name:
            Path(temporary_name).unlink(missing_ok=True)
    return False

def draw_multiline_text(image, text, font, text_color, padding, wrap=30, transparent=False):
    """Draw multi-line centered text on an image."""
    draw = ImageDraw.Draw(image)
    lines = textwrap.wrap(text, width=wrap)
    font_height = getheight(font, text)
    image_width, image_height = image.size
    y = (image_height / 2) - (((font_height + (len(lines) * padding) / len(lines)) * len(lines)) / 2)

    for line in lines:
        line_width, line_height = getsize(font, line)
        if transparent:
            # draw shadow for readability
            shadowcolor = "black"
            for i in range(1, 5):
                offsets = [(-i, -i), (i, -i), (-i, i), (i, i)]
                for ox, oy in offsets:
                    draw.text(((image_width - line_width)/2 + ox, y + oy), line, font=font, fill=shadowcolor)
        draw.text(((image_width - line_width)/2, y), line, font=font, fill=text_color)
        y += line_height + padding

def imagemaker(theme, reddit_obj: dict, txtclr, padding=5, transparent=False) -> int:
    """
    Render images for a Reddit post/story.
    Generates one image per post/comment and a final 'End of Post' frame.
    
    Returns:
        int: Total number of images created (including the "End of Post" frame)
    """
    try:
        texts = reddit_obj.get("thread_post", [])
        if not texts:
            print("Warning: No thread_post content found in reddit_obj")
            return 1  # Return at least 1 for title
            
        reddit_id = re.sub(r"[^\w\s-]", "", reddit_obj["thread_id"])
        output_dir = Path("assets") / "temp" / reddit_id / "png"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Determine font
        font_path = "Roboto-Bold.ttf" if transparent else "Roboto-Regular.ttf"
        font_size = 100
        font_file = Path("fonts") / font_path
        font = ImageFont.truetype(str(font_file), font_size)
        image_size = (1920, 1080)

        print(f"Processing {len(texts)} text segments for story mode...")

        # Generate content images
        for idx, text in track(enumerate(texts), "Rendering Images"):
            processed_text = process_text(text, False)
            cache_hit = _render_or_restore_image(
                output_dir / f"img{idx}.png",
                processed_text,
                theme=theme,
                txtclr=txtclr,
                padding=padding,
                transparent=transparent,
                font=font,
                font_path=font_file,
                image_size=image_size,
            )
            print(f"{'Restored cached' if cache_hit else 'Created'} image: img{idx}.png")

        # Append a final "End of Post" frame
        end_text = "End of Post"
        end_cache_hit = _render_or_restore_image(
            output_dir / f"img{len(texts)}.png",
            end_text,
            theme=theme,
            txtclr=txtclr,
            padding=padding,
            transparent=transparent,
            font=font,
            font_path=font_file,
            image_size=image_size,
        )
        print(f"{'Restored cached' if end_cache_hit else 'Created'} final image: img{len(texts)}.png (End of Post)")
        
        # Return the total number of images created
        total_images = len(texts) + 1  # +1 for the "End of Post" frame
        print(f"Generated {total_images} images total (including End of Post frame)")
        return total_images
        
    except Exception as e:
        print(f"Error in imagemaker: {e}")
        # Fallback: return a reasonable default
        texts = reddit_obj.get("thread_post", [])
        return len(texts) + 1 if texts else 1
