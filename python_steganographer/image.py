"""Image classes for the steganographer server."""

from __future__ import annotations

import io
import math

import imageio.v3 as iio
import numpy as np
import skimage
from numpy.typing import NDArray

from python_steganographer import encryption
from python_steganographer.algorithm import AlgorithmBase, DCTAlgorithm, LSBAlgorithm
from python_steganographer.errors import SteganographyError
from python_steganographer.helpers import bytes_to_str, str_to_bytes

NUM_CHANNELS = 3


class Image:
    """Image class for steganography operations."""

    def __init__(self, algorithm: AlgorithmBase) -> None:
        """Initialize the Image class."""
        self.algorithm = algorithm
        self.array: NDArray[np.uint8] = np.array([])

    @classmethod
    def lsb(cls) -> Image:
        """Initialize the image class with LSB algorithm.

        :return Image: Image instance with LSB algorithm
        """
        return cls(algorithm=LSBAlgorithm())

    @classmethod
    def dct(cls, block_size: int, dct_coefficient: int, quantization_factor: int) -> Image:
        """Initialize the image class with DCT algorithm.

        :param int block_size: Size of DCT blocks (typically 8x8)
        :param int dct_coefficient: Which DCT coefficient to modify (1-based indexing, avoid DC component)
        :param int quantization_factor: Quantization factor for embedding
        :return Image: Image instance with DCT algorithm
        """
        return cls(
            algorithm=DCTAlgorithm(
                block_size=block_size, dct_coefficient=dct_coefficient, quantization_factor=quantization_factor
            )
        )

    def load_image(self, image_bytes: bytes) -> None:
        """Load image from bytes into array.

        :param bytes image_bytes: Image data as bytes
        :raises SteganographyError: If the image doesn't have red, green and blue channels
        """
        array = skimage.io.imread(io.BytesIO(image_bytes))
        if array.ndim != 3 or array.shape[2] < NUM_CHANNELS:  # noqa: PLR2004
            msg = "Use a colour image: the message is hidden in the red, green and blue channels"
            raise SteganographyError(msg)
        self.array = array

    def save_image_to_bytes(self, format_str: str) -> bytes:
        """Save image array to bytes.

        :param str format_str: Image format
        :return bytes: Image data as bytes
        """
        file_extension = f".{format_str}" if not format_str.startswith(".") else format_str
        buffer = io.BytesIO()
        iio.imwrite(buffer, self.array, extension=file_extension)
        buffer.seek(0)
        return buffer.read()

    def encode_channel(self, channel: int, msg: str) -> None:
        """Insert message into specific channel.

        :param int channel: Channel to insert message into (0, 1, 2 for R, G, B respectively)
        :param str msg: Message to insert
        """
        channel_data = self.array[:, :, channel]
        modified_channel = self.algorithm.embed_data(channel_data, msg)
        self.array[:, :, channel] = modified_channel

    def decode_channel(self, channel: int) -> str:
        """Extract message from specific channel.

        :param int channel: Channel to extract message from (0, 1, 2 for R, G, B respectively)
        :return str: Extracted message
        """
        channel_data = self.array[:, :, channel]
        return self.algorithm.extract_data(channel_data)

    def encode(self, msg: str, pin: str) -> None:
        """Encrypt a message with a PIN and hide it in the image array.

        The encrypted message is split across the red, green and blue channels.

        :param str msg: Message to hide in the image
        :param str pin: PIN to encrypt the message with
        :raises SteganographyError: If the message doesn't fit in the image
        """
        payload = bytes_to_str(encryption.encrypt(msg, pin))
        part_size = math.ceil(len(payload) / NUM_CHANNELS)
        if part_size > self.get_channel_capacity():
            error = f"The message is too long for this image, which can hold {self.get_capacity()} characters"
            raise SteganographyError(error)

        for channel in range(NUM_CHANNELS):
            self.encode_channel(channel, payload[channel * part_size : (channel + 1) * part_size])

    def decode(self, pin: str) -> str:
        """Read a message from the image array and decrypt it with a PIN.

        :param str pin: PIN that the message was encrypted with
        :return str: The message
        :raises SteganographyError: If there is no message, or the PIN or algorithm is wrong
        """
        payload = "".join(self.decode_channel(channel) for channel in range(NUM_CHANNELS))
        try:
            payload_bytes = str_to_bytes(payload)
        except ValueError as e:
            error = "No message found with this PIN and algorithm"
            raise SteganographyError(error) from e
        return encryption.decrypt(payload_bytes, pin)

    def encode_to_bytes(self, msg: str, pin: str, format_str: str) -> bytes:
        """Hide a message in the image, save it, and check that the saved image gives the message back.

        Checking the saved image catches every way that the message can be lost, such as a format
        that loses detail (JPEG), or pixels that can't hold the changes that an algorithm makes.

        :param str msg: Message to hide in the image
        :param str pin: PIN to encrypt the message with
        :param str format_str: Image format to save in, such as "png"
        :return bytes: The saved image
        :raises SteganographyError: If the message doesn't fit, or can't be read back from the saved image
        """
        self.encode(msg, pin)
        image_bytes = self.save_image_to_bytes(format_str)

        saved_image = Image(algorithm=self.algorithm)
        saved_image.load_image(image_bytes)
        try:
            readable = saved_image.decode(pin) == msg
        except SteganographyError:
            readable = False

        if not readable:
            error = (
                f"The message couldn't be read back from the encoded {format_str.lstrip('.').upper()} image, "
                "so it wasn't encoded. Use a PNG image, or try the other algorithm."
            )
            raise SteganographyError(error)

        return image_bytes

    def get_channel_capacity(self) -> int:
        """Calculate how many characters of encrypted message one colour channel can hold.

        :return int: Capacity of one channel, in characters
        """
        return self.algorithm.calculate_capacity(self.array[:, :, 0].shape)

    def get_capacity(self) -> int:
        """Calculate the longest message that the image can hold.

        Allows for the encryption's overhead and the base64 encoding of the encrypted message.

        :return int: Longest message, in UTF-8 bytes (one per character for ASCII)
        """
        # The encrypted message is base64: 4 characters for each 3 bytes, split across the channels
        payload_bytes = NUM_CHANNELS * ((NUM_CHANNELS * self.get_channel_capacity()) // 4)
        return max(0, payload_bytes - encryption.PAYLOAD_OVERHEAD)
