"""Уменьшенные копии картинок для списков и превью.

{{ photo|thumb:480 }} вернёт адрес JPEG шириной не больше 480 px. Копия
создаётся при первом показе и лежит в media/thumbs/. Если что-то пошло не
так (нет файла, нет Pillow, нет прав на запись) — отдаём оригинал.
"""
import os

from django import template

register = template.Library()


@register.filter
def thumb(image, width=480):
    try:
        width = int(width)
        source = image.path
        stem = os.path.splitext(image.name)[0]
        name = f"thumbs/{width}/{stem}.jpg"
        target = image.storage.path(name)

        if not os.path.exists(target) or os.path.getmtime(target) < os.path.getmtime(source):
            from PIL import Image

            os.makedirs(os.path.dirname(target), exist_ok=True)
            with Image.open(source) as picture:
                # Прозрачный фон PNG превращаем в белый, иначе в JPEG он станет чёрным
                if picture.mode in ('RGBA', 'LA', 'P'):
                    picture = picture.convert('RGBA')
                    canvas = Image.new('RGB', picture.size, 'white')
                    canvas.paste(picture, mask=picture.split()[-1])
                    picture = canvas
                else:
                    picture = picture.convert('RGB')
                if picture.width > width:
                    height = round(picture.height * width / picture.width)
                    picture = picture.resize((width, height), Image.LANCZOS)
                picture.save(target, 'JPEG', quality=82, optimize=True, progressive=True)

        return image.storage.url(name)
    except Exception:
        try:
            return image.url
        except Exception:
            return ''
