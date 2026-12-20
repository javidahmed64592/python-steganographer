"use client";

import { useState } from "react";

import AlgorithmSelector from "@/components/AlgorithmSelector";
import { decodeImage } from "@/lib/api";
import { AlgorithmType } from "@/lib/types";

interface DecodePanelProps {
  imageData: string;
}

export default function DecodePanel({ imageData }: DecodePanelProps) {
  const [algorithm, setAlgorithm] = useState<AlgorithmType>(AlgorithmType.LSB);
  const [pin, setPin] = useState("");
  const [decodedMessage, setDecodedMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleDecode = async () => {
    setLoading(true);
    setError(null);
    setDecodedMessage(null);

    try {
      const response = await decodeImage({
        imageData,
        pin,
        algorithm,
      });

      setDecodedMessage(response.decodedMessage);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to decode image");
      setDecodedMessage(null);
    } finally {
      setLoading(false);
    }
  };

  const handleCopyMessage = () => {
    if (decodedMessage) {
      navigator.clipboard.writeText(decodedMessage);
    }
  };

  return (
    <div className="space-y-4">
      <AlgorithmSelector selected={algorithm} onChange={setAlgorithm} />

      {/* PIN Input */}
      <div className="space-y-2">
        <label
          htmlFor="decode-pin"
          className="text-sm font-medium text-text-secondary"
        >
          PIN
        </label>
        <input
          id="decode-pin"
          type="password"
          autoComplete="off"
          value={pin}
          onChange={e => setPin(e.target.value)}
          placeholder="The PIN the message was encoded with"
          className="w-full rounded border border-terminal-border bg-terminal-bg p-3 font-mono text-sm text-text-secondary focus:outline-none focus:ring-2 focus:ring-neon-green"
        />
      </div>

      {/* Decode Button */}
      <button
        onClick={handleDecode}
        disabled={loading || !pin}
        className="w-full rounded bg-neon-green px-6 py-3 font-semibold text-background transition-all hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {loading ? "Decoding..." : "Decode Message"}
      </button>

      {/* Error Message */}
      {error && (
        <div className="rounded border border-neon-red bg-neon-red/10 p-3 text-sm text-neon-red">
          {error}
        </div>
      )}

      {/* Decoded Message Display */}
      {decodedMessage !== null && (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-sm font-medium text-text-secondary">
              Decoded Message
            </label>
            <button
              onClick={handleCopyMessage}
              className="text-xs text-neon-blue transition-colors hover:text-neon-green"
            >
              Copy to Clipboard
            </button>
          </div>
          <div className="relative rounded border border-terminal-border bg-terminal-bg p-4">
            {decodedMessage ? (
              <p className="whitespace-pre-wrap font-mono text-sm text-neon-green">
                {decodedMessage}
              </p>
            ) : (
              <p className="font-mono text-sm italic text-text-muted">
                No message found in image
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
