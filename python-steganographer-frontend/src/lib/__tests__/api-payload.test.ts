import api, { decodeImage, encodeImage } from "@/lib/api";
import { AlgorithmType } from "@/lib/types";

// The requests that the page sends, in the backend's snake_case
describe("API payloads", () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  it("sends the PIN with an encode request", async () => {
    const post = jest.spyOn(api, "post").mockResolvedValue({
      data: {
        message: "Image encoded successfully",
        timestamp: "2026-01-01T12:00:00Z",
        image_data: "encoded",
      },
    });

    const result = await encodeImage({
      imageData: "image",
      outputFormat: "png",
      message: "Secret",
      pin: "1234",
      algorithm: AlgorithmType.DCT,
    });

    expect(post).toHaveBeenCalledWith("/image/encode", {
      image_data: "image",
      output_format: "png",
      message: "Secret",
      pin: "1234",
      algorithm: AlgorithmType.DCT,
    });
    expect(result.imageData).toBe("encoded");
  });

  it("sends the PIN with a decode request", async () => {
    const post = jest.spyOn(api, "post").mockResolvedValue({
      data: {
        message: "Image decoded successfully",
        timestamp: "2026-01-01T12:00:00Z",
        decoded_message: "Secret",
      },
    });

    const result = await decodeImage({
      imageData: "image",
      pin: "1234",
      algorithm: AlgorithmType.LSB,
    });

    expect(post).toHaveBeenCalledWith("/image/decode", {
      image_data: "image",
      pin: "1234",
      algorithm: AlgorithmType.LSB,
    });
    expect(result.decodedMessage).toBe("Secret");
  });

  it("shows the server's reason when a decode is refused", async () => {
    jest.spyOn(api, "post").mockRejectedValue(
      Object.assign(new Error("Request failed with status code 400"), {
        isAxiosError: true,
        response: {
          status: 400,
          statusText: "Bad Request",
          data: { detail: "No message found with this PIN and algorithm" },
        },
      })
    );

    await expect(
      decodeImage({
        imageData: "image",
        pin: "0000",
        algorithm: AlgorithmType.LSB,
      })
    ).rejects.toThrow("No message found with this PIN and algorithm");
  });
});
