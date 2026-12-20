"""Classes for steganography algorithms."""

import math

import numpy as np
from numpy.typing import NDArray
from scipy.fft import dct, idct

from python_steganographer.algorithm import AlgorithmBase
from python_steganographer.constants import NUM_BITS
from python_steganographer.errors import SteganographyError
from python_steganographer.helpers import bytes_list_to_msg, msg_to_bytes_list


class DCTAlgorithm(AlgorithmBase):
    """DCT (Discrete Cosine Transform) steganography algorithm.

    This algorithm hides data by modifying DCT coefficients in image blocks.
    It provides better resistance to compression and some image processing
    operations compared to LSB methods.
    """

    def __init__(
        self,
        block_size: int,
        dct_coefficient: int,
        quantization_factor: int,
    ) -> None:
        """Initialize DCT algorithm.

        :param int block_size: Size of DCT blocks (typically 8x8)
        :param int dct_coefficient: Which DCT coefficient to modify (1-based indexing, avoid DC component)
        :param int quantization_factor: Quantization factor for embedding
        """
        if block_size <= 0 or (block_size & (block_size - 1)) != 0:
            msg = "block_size must be a positive power of 2"
            raise ValueError(msg)

        if not 1 <= dct_coefficient < block_size * block_size:
            msg = f"dct_coefficient must be between 1 and {block_size * block_size - 1}"
            raise ValueError(msg)

        if quantization_factor <= 0:
            msg = "quantization_factor must be positive"
            raise ValueError(msg)

        self.block_size = block_size
        self.dct_coefficient = dct_coefficient
        self.quantization_factor = quantization_factor

    def embed_data(self, channel: NDArray[np.uint8], data: str) -> NDArray[np.uint8]:
        """Embed data into image channel using DCT steganography.

        Each bit is stored in one block, and only the blocks that hold a bit are changed.

        :param NDArray[np.uint8] channel: Image channel to embed data into
        :param str data: Data to embed
        :return NDArray[np.uint8]: Modified channel with embedded data
        """
        super().embed_data(channel, data)

        msg_bits = msg_to_bytes_list(data + "\0")  # Add null terminator
        result = channel.copy()

        for (row, col), bit in zip(self.block_origins(channel.shape), msg_bits, strict=False):
            block = result[row : row + self.block_size, col : col + self.block_size].astype(np.float64)
            result[row : row + self.block_size, col : col + self.block_size] = self.embed_bit_in_block(block, bit)

        return result

    def embed_bit_in_block(self, block: NDArray[np.float64], bit: int) -> NDArray[np.uint8]:
        """Embed one bit in a block, so that the bit can be read back from the block's pixel values.

        The changed coefficient has to survive the pixels being rounded and clipped to 0-255. Near pure
        black or white, clipping can undo the change, so the block's pixels are pulled in from the
        extremes if the bit doesn't read back otherwise.

        :param NDArray[np.float64] block: Block of pixel values
        :param int bit: Bit to embed (0 or 1)
        :return NDArray[np.uint8]: Block of pixel values that holds the bit
        :raises SteganographyError: If the block can't hold the bit
        """
        coeff_row, coeff_col = DCTAlgorithm.get_dct_coefficient_position(self.dct_coefficient, self.block_size)
        # Largest change to a pixel: the coefficient moves by at most 3 quantization steps, times
        # the largest value of a DCT basis function, which is 2 / block_size
        margin = math.ceil(3 * self.quantization_factor * 2 / self.block_size) + 1

        for clamp in (0, margin):
            dct_block = DCTAlgorithm.apply_dct_2d(np.clip(block, clamp, 255 - clamp))
            coeff = DCTAlgorithm.embed_bit_in_dct_coefficient(
                dct_block[coeff_row, coeff_col], bit, self.quantization_factor
            )

            # Values with the same parity, nearest first
            for offset in (0, 2 * self.quantization_factor, -2 * self.quantization_factor):
                dct_block[coeff_row, coeff_col] = coeff + offset
                pixels = np.clip(np.rint(DCTAlgorithm.apply_idct_2d(dct_block)), 0, 255)
                stored = DCTAlgorithm.apply_dct_2d(pixels)[coeff_row, coeff_col]
                if DCTAlgorithm.extract_bit_from_dct_coefficient(stored, self.quantization_factor) == bit:
                    return pixels.astype(np.uint8)

        msg = "This image can't hold the message with DCT. Try LSB, or another image."
        raise SteganographyError(msg)

    def extract_data(self, channel: NDArray[np.uint8]) -> str:
        """Extract data from image channel using DCT steganography.

        Stops at the null terminator, so only the blocks that hold the message are read.

        :param NDArray[np.uint8] channel: Image channel to extract data from
        :return str: Extracted data
        """
        coeff_row, coeff_col = DCTAlgorithm.get_dct_coefficient_position(self.dct_coefficient, self.block_size)

        extracted_bits: list[int] = []
        for row, col in self.block_origins(channel.shape):
            block = channel[row : row + self.block_size, col : col + self.block_size].astype(np.float64)
            coeff_value = DCTAlgorithm.apply_dct_2d(block)[coeff_row, coeff_col]
            extracted_bits.append(DCTAlgorithm.extract_bit_from_dct_coefficient(coeff_value, self.quantization_factor))

            if len(extracted_bits) % NUM_BITS == 0 and not any(extracted_bits[-NUM_BITS:]):
                break

        return bytes_list_to_msg(extracted_bits)

    def block_origins(self, channel_shape: tuple[int, ...]) -> list[tuple[int, int]]:
        """List the top left corner of each complete block, row by row.

        :param tuple[int, ...] channel_shape: Shape of the image channel
        :return list[tuple[int, int]]: (row, col) of each block's top left pixel
        """
        h, w = channel_shape[0], channel_shape[1]
        return [
            (row, col)
            for row in range(0, h - h % self.block_size, self.block_size)
            for col in range(0, w - w % self.block_size, self.block_size)
        ]

    def calculate_capacity(self, channel_shape: tuple[int, ...]) -> int:
        """Calculate data capacity for this channel using DCT.

        Capacity depends on the number of complete blocks that fit in the image.
        Each block can store 1 bit, so capacity = (num_blocks - null_terminator_bits) / 7 characters.

        :param tuple[int, ...] channel_shape: Shape of the image channel
        :return int: Maximum number of characters that can be embedded
        """
        if len(channel_shape) != 2:  # noqa: PLR2004
            msg = "DCT algorithm requires 2D channel shape"
            raise ValueError(msg)

        h, w = channel_shape
        # Calculate number of complete blocks
        num_blocks_h = h // self.block_size
        num_blocks_w = w // self.block_size
        total_blocks = num_blocks_h * num_blocks_w

        # Reserve space for null terminator (7 bits for '\0')
        available_bits = max(0, total_blocks - NUM_BITS)

        # Each character needs 7 bits
        return available_bits // NUM_BITS

    @staticmethod
    def get_dct_coefficient_position(coeff_index: int, block_size: int) -> tuple[int, int]:
        """Get the (row, col) position for a given DCT coefficient index.

        Uses a simple row-major ordering but skips the DC component at (0,0).
        For a 1-based coefficient index, maps to appropriate 2D coordinates.

        :param int coeff_index: 1-based coefficient index (1 means first AC coefficient)
        :param int block_size: Size of the DCT block
        :return tuple[int, int]: (row, col) position in the DCT block
        """
        if coeff_index < 1:
            msg = "DCT coefficient index must be >= 1 to avoid DC component"
            raise ValueError(msg)

        # Convert to 0-based and add 1 to skip DC component at (0,0)
        linear_index = coeff_index  # This skips (0,0) since we start from 1

        # Simple row-major ordering
        row = linear_index // block_size
        col = linear_index % block_size

        # If we're at the first position (0,0), move to (0,1) to avoid DC
        if row == 0 and col == 0:
            col = 1

        return (row, col)

    @staticmethod
    def apply_dct_2d(block: NDArray[np.float64]) -> NDArray[np.float64]:
        """Apply 2D DCT to an image block.

        :param NDArray[np.float64] block: 8x8 image block to transform
        :return NDArray[np.float64]: DCT coefficients
        """
        return dct(dct(block.T, norm="ortho").T, norm="ortho")  # type: ignore[no-any-return]

    @staticmethod
    def apply_idct_2d(dct_block: NDArray[np.float64]) -> NDArray[np.float64]:
        """Apply 2D inverse DCT to DCT coefficients.

        :param NDArray[np.float64] dct_block: DCT coefficients to transform back
        :return NDArray[np.float64]: Reconstructed image block
        """
        return idct(idct(dct_block.T, norm="ortho").T, norm="ortho")  # type: ignore[no-any-return]

    @staticmethod
    def embed_bit_in_dct_coefficient(dct_coeff: float, bit: int, quantization: int) -> float:
        """Embed a bit in a DCT coefficient using quantization.

        :param float dct_coeff: Original DCT coefficient
        :param int bit: Bit to embed (0 or 1)
        :param int quantization: Quantization factor
        :return float: Modified DCT coefficient
        """
        # Quantize the coefficient
        quantized = round(dct_coeff / quantization)

        # Embed bit by making coefficient even (bit=0) or odd (bit=1)
        if bit == 0:
            # Make even
            if quantized % 2 == 1:
                quantized -= 1
        elif bit == 1:
            # Make odd
            if quantized % 2 == 0:
                quantized += 1

        # Scale back
        return quantized * quantization

    @staticmethod
    def extract_bit_from_dct_coefficient(dct_coeff: float, quantization: int) -> int:
        """Extract a bit from a DCT coefficient.

        :param float dct_coeff: DCT coefficient to extract bit from
        :param int quantization: Quantization factor used during embedding
        :return int: Extracted bit (0 or 1)
        """
        # Quantize the coefficient
        quantized = round(dct_coeff / quantization)

        # Extract bit from parity (even=0, odd=1)
        return quantized % 2
