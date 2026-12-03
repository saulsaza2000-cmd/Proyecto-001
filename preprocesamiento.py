
from PIL import Image

def preprocesar_simbolo(imagen):

    imagen = imagen.convert("L")

    mascara = imagen.point(
        lambda pixel: 255 if pixel < 180 else 0
    )

    limites = mascara.getbbox()

    if limites is None:
        raise ValueError("No se encontro un simbolo.")

    simbolo = imagen.crop(limites)

    ancho, alto = simbolo.size

    lado = max(1, int(max(ancho, alto) * 1.35))

    fondo = Image.new("L", (lado, lado), 255)

    fondo.paste(
        simbolo,
        (
            (lado - ancho) // 2,
            (lado - alto) // 2
        )
    )

    return fondo.resize(
        (128, 128),
        Image.Resampling.BILINEAR
    ).convert("RGB")
