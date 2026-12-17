# Python Steganographer

Hides encrypted messages in images, and reads them back.
FastAPI backend with a Next.js frontend, exported as static files and served by the backend.

The server extends `TemplateServer` from [python-template-server](https://github.com/javidahmed64592/python-template-server), which provides configuration, middleware, rate limiting, logging and static files. Change shared behaviour there, then run `uv lock --upgrade-package python-template-server` here.

## Layout

- `python_steganographer/image.py` - `Image`: loads an image and encodes or decodes a message across its colour channels
- `python_steganographer/algorithm/` - `AlgorithmBase`, with `LSBAlgorithm` (pixel bits) and `DCTAlgorithm` (frequency blocks)
- `python_steganographer/encryption.py` - `EncryptionHandler`: AES for the message, RSA for the AES key
- `python_steganographer/routers/image_router.py` - `/api/image/encode`, `/decode` and `/capacity`
- `python-steganographer-frontend/src/app/home/` - The only page, with encode and decode panels
- `configuration/config.json` - DCT and encryption settings, alongside the template's settings

## How a Message Is Stored

Each encode creates a new RSA key pair, AES key and initialization vector.

| Channel | Contents |
| --- | --- |
| Red | Initialization vector and encrypted message |
| Green | AES key, encrypted with the RSA public key |
| Blue | RSA private key, without its PEM header and footer |

The private key travels in the image, so **anyone with the image can read the message**. This hides messages, but doesn't keep them secret from someone who knows to look. Don't describe it as secure encryption.

## Rules That Are Easy to Break

- **There is no login in this app.** nginx checks it through rocket-auth-server, so the container publishes no ports and joins the external `authnet` network. Anyone who can reach the port directly has full access, so never publish it beyond `127.0.0.1`.
- **`NGINX_PROXY_URL`:** when it's set, requests without an `X-Forwarded-Proto` header are redirected to that URL, apart from ones from `127.0.0.1`. Leave it empty for local development.
- **Encode and decode must agree** on channel order, algorithm and the settings in `config.json`. Changing any of them makes existing images unreadable.
- **`iv_size` has to stay at 16.** `EncryptionHandler.decrypt()` has 16 written into it, and AES needs that size anyway.
- **Both algorithms need a lossless image format** such as PNG. JPEG destroys the message, even with DCT and at the highest quality. The page saves in the format of the uploaded image, so JPEG uploads lose the message.
- **Capacity is per channel,** and the private key has to fit as well as the message. Small images can fail whatever the message length.

## Commands

```sh
uv sync --all-extras             # Install dependencies
uv run python-steganographer     # Start the server on http://localhost:8000
uv run -m pytest                 # Run tests with coverage (minimum 80%)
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
