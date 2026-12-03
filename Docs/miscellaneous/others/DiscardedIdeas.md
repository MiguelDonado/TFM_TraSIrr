**Purpose**: Track ideas that were considered (or even implemented) and discarded at the end, and why.
**Structure of the document**: one section per idea (what it was + why it was discarded + when to reconsider it)

# Discarded Ideas

## 1. Migrate from pip to uv

**Why it was discarded**
- The current setup works and already pins exact versions.
- It requires changing the Dockerfile and `.dockerignore`, and rebuilding and pushing the image to Docker Hub.

