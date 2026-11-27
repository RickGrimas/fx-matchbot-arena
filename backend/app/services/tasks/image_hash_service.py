import hashlib
import io
from typing import Tuple
from PIL import Image


class ImageHashService:
    @staticmethod
    def calculate_sha256(image_bytes: bytes) -> str:
        """Calculates exact SHA256 cryptographic hash of image bytes."""
        return hashlib.sha256(image_bytes).hexdigest()

    @staticmethod
    def calculate_dhash(image_bytes: bytes, hash_size: int = 8) -> str:
        """
        Calculates Difference Hash (dHash) for visual perceptual similarity.
        Resistant to minor compression, re-encoding, and scaling differences.
        """
        try:
            image = Image.open(io.BytesIO(image_bytes))
            # Convert to grayscale and resize to (hash_size + 1, hash_size)
            image = image.convert('L').resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
            pixels = list(image.getdata())

            # Compare adjacent pixels
            difference = []
            for row in range(hash_size):
                for col in range(hash_size):
                    pixel_left = pixels[row * (hash_size + 1) + col]
                    pixel_right = pixels[row * (hash_size + 1) + col + 1]
                    difference.append(pixel_left > pixel_right)

            # Convert boolean array to hex string
            decimal_value = 0
            hex_string = []
            for index, value in enumerate(difference):
                if value:
                    decimal_value += 2 ** (index % 4)
                if (index % 4) == 3:
                    hex_string.append(hex(decimal_value)[2:])
                    decimal_value = 0

            return "".join(hex_string)
        except Exception:
            # Fallback to sha256 if PIL fails to open
            return ImageHashService.calculate_sha256(image_bytes)

    @staticmethod
    def hamming_distance(hash1: str, hash2: str) -> int:
        """Calculates Hamming distance between two hex hash strings. Distance < 5 indicates duplicate image."""
        if not hash1 or not hash2 or len(hash1) != len(hash2):
            return 999
        return sum(c1 != c2 for c1, c2 in zip(hash1, hash2))


image_hash_service = ImageHashService()
