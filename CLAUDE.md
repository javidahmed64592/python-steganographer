# Python Steganographer

Hides encrypted messages in images, and reads them back.
FastAPI backend with a Next.js frontend, exported as static files and served by the backend.

The server extends `TemplateServer` from [python-template-server](https://github.com/javidahmed64592/python-template-server), which provides configuration, middleware, rate limiting, logging and static files. Change shared behaviour there, then run `uv lock --upgrade-package python-template-server` here.

## Layout

- `python_steganographer/image.py` - `Image`: loads an image and encodes or decodes a message across its colour channels
- `python_steganographer/algorithm/` - `AlgorithmBase`, with `LSBAlgorithm` (pixel bits) and `DCTAlgorithm` (frequency blocks)
- `python_steganographer/encryption.py` - Encrypts a message with a PIN: scrypt for the key, AES-GCM for the message
- `python_steganographer/errors.py` - `SteganographyError`, for failures the user can act on, which the router returns as `400` with their message
- `python_steganographer/routers/image_router.py` - `/api/image/encode`, `/decode` and `/capacity`
- `python-steganographer-frontend/src/app/home/` - The only page, with encode and decode panels
- `configuration/config.json` - DCT settings, alongside the template's settings

## How a Message Is Stored

Each encode makes a new random salt and nonce. The key is derived from the PIN with scrypt and the salt, and the message is encrypted with AES-GCM. The payload is the salt (16 bytes), the nonce (12) and the ciphertext with its tag (16), 44 bytes more than the message. Its base64 text is split into three parts, in the red, green and blue channels, each ending with a null character.

Nothing but the payload is in the image, so a message can't be read without its PIN. GCM is authenticated, so a wrong PIN raises an error instead of giving garbage. Anyone with the image can still try PINs, so a short PIN is only as strong as its number of possibilities: say so rather than calling it secure.

`Image.encode_to_bytes` saves the encoded image, loads it again and decodes it, and refuses to return an image that doesn't give the message back. Keep that check: it is what stops a JPEG, or pixels that an algorithm can't change enough, from losing a message without anyone noticing.

## Rules That Are Easy to Break

- **There is no login in this app.** nginx checks it through rocket-auth-server, so the container publishes no ports and joins the external `authnet` network. Anyone who can reach the port directly has full access, so never publish it beyond `127.0.0.1`.
- **`NGINX_PROXY_URL`:** only makes the page show a log out button, which needs rocket-auth-server. Leave it empty for local development.
- **Encode and decode must agree** on how the payload is split across the channels, the algorithm, the settings in `config.json`, and the constants in `encryption.py`. Changing any of them makes existing images unreadable. Images encoded before PINs, with RSA, can't be read any more.
- **Both algorithms need a lossless image format** such as PNG. JPEG destroys the message, even with DCT and at the highest quality. The page saves in the format of the uploaded image, so encoding a JPEG upload is refused by the read-back check.
- **DCT checks each bit as it embeds it.** Rounding and clipping to 0-255 can undo a change to the coefficient, so `DCTAlgorithm.embed_bit_in_block` reads the bit back, and pulls the block's pixels in from pure black and white if it has to.
- **Capacity is the longest message, in UTF-8 bytes,** after the encryption's overhead and base64, across the three channels. The page counts a message the same way.
- **`IMAGE_ROUTER` is shared by every test,** and keeps the routes that each test adds. The `client` fixture gives its server a new `ImageRouter` for that reason.

## Commands

```sh
uv sync --all-extras             # Install dependencies
uv run python-steganographer     # Start the server on http://localhost:8000
uv run -m pytest                 # Run tests with coverage (minimum 80%), including tests/test_end_to_end.py, which uses the real API
uv run -m ty check .             # Type checking
uv run -m ruff check .           # Linting
uv run -m ruff format .          # Formatting

# Frontend, from python-steganographer-frontend/
npm ci                           # Install dependencies
npm run dev                      # Start on http://localhost:3000, with /api sent to the backend in ../.env
npm run quality                  # Type checking, linting and formatting
npm run test:coverage            # Run tests with coverage

# Docker, without needing nginx or the authnet network
export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml  # Publishes on 127.0.0.1 only
docker compose up --build -d
docker compose down
```

## Conventions

- Docstrings on everything, with `:param type name:` fields. Type hints everywhere.
- Endpoints return a subclass of `BaseResponse` (`message` and `timestamp`) and are registered with `add_route(..., limited=True)`. Errors are raised as `HTTPException`.
- Keep `src/lib/types.ts` in step with `models.py`.
- These frontend files are the same in `pi-dashboard`, so change both: `src/app/globals.css` (the neon terminal theme), `src/app/not-found.tsx`, `Footer`, `HealthIndicator` and `Navigation` in `src/components/`, and their tests. What differs between the sites is in `src/lib/site.ts`.
- The version must match in `pyproject.toml`, `uv.lock` and the frontend's `package.json`. Merging a new version to `main` publishes a release and a Docker image.
