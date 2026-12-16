## Python Steganographer v{{VERSION}}

**FastAPI steganography server with hybrid encryption.**

### Quick Start

```bash
# Download and extract
wget https://github.com/{{REPOSITORY}}/releases/download/v{{VERSION}}/{{PACKAGE_NAME}}_{{VERSION}}.tar.gz
tar -xzf {{PACKAGE_NAME}}_{{VERSION}}.tar.gz
cd {{PACKAGE_NAME}}_{{VERSION}}

# Set up environment variables
cp .env.example .env

# Run the container using Docker Compose
docker compose up -d
```

### Access

The container publishes no ports. It joins the `authnet` Docker network created by [rocket-auth-server](https://github.com/javidahmed64592/rocket-auth-server), whose nginx proxy serves it behind a login. See the README for details.

### Documentation

- [README](https://github.com/{{REPOSITORY}}/blob/main/README.md)
- [API Documentation](https://github.com/{{REPOSITORY}}/blob/main/docs/API.md)
