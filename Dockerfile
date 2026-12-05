# Glama introspection image: stdio MCP server `aside-jav-mcp` (no runtime deps).
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE NOTICE ./
COPY src ./src
RUN pip install --no-cache-dir .
ENTRYPOINT ["aside-jav-mcp"]
