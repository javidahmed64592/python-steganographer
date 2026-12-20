[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=ffd343)](https://docs.python.org/3.13/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Latest-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16-black?style=flat-square&logo=next.js&logoColor=white)](https://nextjs.org/)
[![CI](https://img.shields.io/github/actions/workflow/status/javidahmed64592/python-steganographer/ci.yml?branch=main&style=flat-square&label=CI&logo=github)](https://github.com/javidahmed64592/python-steganographer/actions/workflows/ci.yml)
[![Build](https://img.shields.io/github/actions/workflow/status/javidahmed64592/python-steganographer/build.yml?branch=main&style=flat-square&label=Build&logo=github)](https://github.com/javidahmed64592/python-steganographer/actions/workflows/build.yml)
[![Docs](https://img.shields.io/github/actions/workflow/status/javidahmed64592/python-steganographer/docs.yml?branch=main&style=flat-square&label=Docs&logo=github)](https://github.com/javidahmed64592/python-steganographer/actions/workflows/docs.yml)
[![Docker](https://img.shields.io/github/actions/workflow/status/javidahmed64592/python-steganographer/docker.yml?branch=main&style=flat-square&label=Docker&logo=github)](https://github.com/javidahmed64592/python-steganographer/actions/workflows/docker.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

<!-- omit from toc -->
# Python Steganographer

Hides messages in images, and reads them back. The changes to the image are too small to see.

<!-- omit from toc -->
## Table of Contents
- [Features](#features)
- [How Private Is It?](#how-private-is-it)
- [Choosing an Image and an Algorithm](#choosing-an-image-and-an-algorithm)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
  - [Installation](#installation)
  - [Configuration](#configuration)
  - [Managing the Container](#managing-the-container)
- [Running Behind rocket-auth-server](#running-behind-rocket-auth-server)
- [API](#api)
- [Development](#development)
- [License](#license)

## Features

- **Encode:** hide a message in an image, and download the result
- **Decode:** read a message from an image
- **Capacity:** see how much an image can hold
- **Two algorithms:** LSB changes the last bit of each pixel, and DCT changes the frequencies in blocks of pixels

## How Private Is It?

It hides messages, but **doesn't keep them secret from someone who knows to look**. Each message is encrypted with a new AES key, which is encrypted with a new RSA key, but the RSA private key is hidden in the image too. Anyone with the image and this app can read the message.

## Choosing an Image and an Algorithm

**Use PNG images.** The result is saved in the format of the image you upload, and a format that loses detail, such as JPEG, destroys the message. So does sending the result through an app that compresses images.

| | LSB | DCT |
| --- | --- | --- |
| Holds | One bit per pixel, in each colour channel | One bit per block of 8 × 8 pixels, in each colour channel |
| Smallest square image | About 120 × 120 pixels | About 900 × 900 pixels |

An image has to fit the keys as well as the message, which is why small images don't work even for short messages. Decode with the algorithm that the message was encoded with.

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) with the Compose plugin
- [rocket-auth-server](https://github.com/javidahmed64592/rocket-auth-server), or another nginx setup that puts a login in front of the app

## Quick Start

### Installation

Download the latest release from [GitHub Releases](https://github.com/javidahmed64592/python-steganographer/releases) and extract it.

### Configuration

Rename `.env.example` to `.env` and edit it to configure the server.

| Variable | Description |
| --- | --- |
| `HOST` | Address to listen on (default: `0.0.0.0`) |
| `PORT` | Port to listen on (default: `8000`) |
| `NGINX_PROXY_URL` | Public address of the site, such as `https://stego.example.com`. When it's set, the page shows a log out button. |

The DCT and encryption settings are in [`config.json`](configuration/config.json). Images can only be decoded with the settings they were encoded with, so changing them makes existing images unreadable.

### Managing the Container

```sh
# Start the container
docker compose up -d

# Stop the container
docker compose down

# Update to the latest version
docker compose pull && docker compose up -d

# View the logs
docker compose logs -f python-steganographer
```

## Running Behind rocket-auth-server

[rocket-auth-server](https://github.com/javidahmed64592/rocket-auth-server) puts one login in front of every site on the home network. There is no login in the app itself, so it must only be reachable through that nginx. The container publishes no ports, and joins the `authnet` Docker network, which rocket-auth-server creates, so start that one first.

Then follow its [guide to adding a protected site](https://github.com/javidahmed64592/rocket-auth-server#adding-a-new-protected-site), with:

| Subdomain | Container | Port |
| --- | --- | --- |
| `stego` | `python-steganographer` | `PORT` in `.env`, `8000` by default |

In the `server` block, add `client_max_body_size 32m;`. Without it, nginx refuses images over about 750 KB, which includes most photos from a phone. The page sends images as base64, which is a third larger than the file. It can't go in the `location` block, as the login check would still have the default limit.

To try the app on your own computer without the proxy, see [Development](#development).

## API

The page uses the API at `/api`, which other programs can use too. Images are sent and returned as base64, and `algorithm` is `lsb` or `dct`.

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| GET | `/api/health` | | That the server is running |
| POST | `/api/image/encode` | `image_data`, `message`, `algorithm`, `output_format` | `image_data` |
| POST | `/api/image/decode` | `image_data`, `algorithm` | `decoded_message` |
| POST | `/api/image/capacity` | `image_data`, `algorithm` | `capacity_characters`, for one colour channel |

For example, to hide a message in `image.png` with the app running on your own computer:

```sh
jq -n --rawfile image <(base64 -w0 image.png) \
  '{image_data: $image, message: "Hello", algorithm: "lsb", output_format: "png"}' |
  curl -s -H "Content-Type: application/json" -d @- http://localhost:8000/api/image/encode |
  jq -r .image_data | base64 -d > encoded.png
```

## Development

The [Software Maintenance Guide](https://javidahmed64592.github.io/python-steganographer/smg.html) explains how to run the app without Docker, how to test changes and how to release them.

To build and run the container from this repository, without needing nginx:

```sh
cp .env.example .env
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d
```

This publishes the app at <http://localhost:8000>, for this computer only.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
