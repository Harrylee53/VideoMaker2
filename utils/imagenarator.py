import os
import re
import textwrap
from PIL import Image, ImageDraw, ImageFont
from TTS.engine_wrapper import process_text
from utils.console import thread_safe_track as track
from utils.fonts import getheight, getsize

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
        output_dir = f"assets/temp/{reddit_id}/png"
        os.makedirs(output_dir, exist_ok=True)

        # Determine font
        font_path = "Roboto-Bold.ttf" if transparent else "Roboto-Regular.ttf"
        font_size = 100
        font = ImageFont.truetype(os.path.join("fonts", font_path), font_size)
        image_size = (1920, 1080)

        print(f"Processing {len(texts)} text segments for story mode...")

        # Generate content images
        for idx, text in track(enumerate(texts), "Rendering Images"):
            img = Image.new("RGBA", image_size, theme)
            processed_text = process_text(text, False)
            draw_multiline_text(img, processed_text, font, txtclr, padding, wrap=30, transparent=transparent)
            img.save(f"{output_dir}/img{idx}.png")
            print(f"Created image: img{idx}.png")

        # Append a final "End of Post" frame
        end_image = Image.new("RGBA", image_size, theme)
        end_text = "End of Post"
        draw_multiline_text(end_image, end_text, font, txtclr, padding, wrap=30, transparent=transparent)
        end_image.save(f"{output_dir}/img{len(texts)}.png")
        print(f"Created final image: img{len(texts)}.png (End of Post)")
        
        # Return the total number of images created
        total_images = len(texts) + 1  # +1 for the "End of Post" frame
        print(f"Generated {total_images} images total (including End of Post frame)")
        return total_images
        
    except Exception as e:
        print(f"Error in imagemaker: {e}")
        # Fallback: return a reasonable default
        texts = reddit_obj.get("thread_post", [])
        return len(texts) + 1 if texts else 1