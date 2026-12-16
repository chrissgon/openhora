# The image the reference fetcher runs in (providers/fetcher/ytdlp.py builds it with `build --confirmed`, one command the person
# starts; nothing in the repository builds or pulls it by itself, and nothing downloads the tool any other way).
#
# What is pinned, and how:
#   - the base image, by the digest of its multi-architecture index: the same base, snapshot and package archive as the transcriber's
#     and the renderer's images, so the ffmpeg is the one package version of the common image;
#   - the package index, by a dated snapshot of the Debian archive;
#   - the voice separator (deep-filter 0.5.6, one prebuilt binary with the DeepFilterNet3 weights inside), by version, URL, size and sha256 for
#     each Docker architecture (separator-pin.json): downloaded by _fetch_tool.py from the pinned release, which stops when the file differs
#     from the pin and refuses an architecture the pin has no entry for. The pin's hashes were taken by a person from the release's files
#     (GitHub publishes no digest for them); the licence reading is in the pin and in docs/decisions/. Used only by the measure container;
#   - the download tool (yt-dlp, the platform-independent file run by python3), by version, size and sha256 (tool-pin.json). The
#     build passes them as build arguments, stops when the file it downloads differs from any of them, and `build` refuses to start
#     while the pin is not filled. Nothing is installed with pip, at build time or at run time.
#
# What the image holds: python3, ffmpeg (with ffprobe), the CA certificates, the pinned tool file, the pinned separator binary, the pinned wheels (wheel-pin.json: curl_cffi,
# cffi, certifi, pycparser) and this folder's own scripts. No compiler,
# a non-root user. The host starts it as three kinds of container (see ytdlp.py): the proxy, the only one with a way out; the fetch, on an
# internal network whose only other member is the proxy; and the measure, with no network at all. Every one has a read-only root file
# system, no capability and no environment variable of the host.

# debian:bookworm-20261005-slim
FROM debian@sha256:7c7b2c966bc9ee8cedfeef67e0e279108992c77681fa595db4a9d65c06ccc587

ARG DEBIAN_FRONTEND=noninteractive
# Set by the builder to the Docker architecture being built (amd64 or arm64).
ARG TARGETARCH
ARG DEBIAN_SNAPSHOT=20261006T000000Z
# Set by `build --confirmed` from tool-pin.json and the hash of this folder's definition.
ARG DEFINITION_HASH=unset
ARG TOOL_VERSION
ARG TOOL_URL
ARG TOOL_SIZE
ARG TOOL_SHA256
ARG TOOL_REDIRECT_HOSTS

RUN rm -f /etc/apt/sources.list.d/debian.sources \
    && printf '%s\n' \
      "deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/${DEBIAN_SNAPSHOT} bookworm main" \
      "deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/${DEBIAN_SNAPSHOT} bookworm-updates main" \
      "deb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/${DEBIAN_SNAPSHOT} bookworm-security main" \
      > /etc/apt/sources.list \
    && printf 'Acquire::Retries "5";\n' > /etc/apt/apt.conf.d/80-retries \
    && apt-get update && apt-get install -y --no-install-recommends ffmpeg python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt /var/log/apt /var/log/dpkg.log

# The tool: downloaded by _fetch_tool.py, which refuses a file whose size or sha256 differs from the pin, follows exactly one redirect and
# only to https on a host of the pin's redirect_hosts, and writes the file read-only.
COPY _fetch_tool.py /opt/fetcher/_fetch_tool.py
RUN test -n "${TOOL_URL}" -a -n "${TOOL_SHA256}" -a -n "${TOOL_SIZE}" -a -n "${TOOL_REDIRECT_HOSTS}" \
      || { echo "tool-pin.json is not filled: run pin-show, then fill the pin from the release's metadata first" >&2; exit 1; } \
    && python3 -I /opt/fetcher/_fetch_tool.py "${TOOL_URL}" "${TOOL_SIZE}" "${TOOL_SHA256}" "${TOOL_REDIRECT_HOSTS}" /opt/fetcher/yt-dlp

# The voice separator: the binary of this build's architecture, downloaded by _fetch_tool.py (size and sha256 checked against separator-pin.json, one
# redirect to a host of the pin, read-only). An architecture with no entry in the pin stops the build. It runs only in the measure container, which has
# no network.
COPY separator-pin.json /opt/fetcher/separator-pin.json
RUN test -n "${TARGETARCH}" || { echo "TARGETARCH is not set: build with BuildKit" >&2; exit 1; } \
    && python3 -I /opt/fetcher/_fetch_tool.py separator /opt/fetcher/separator-pin.json "${TARGETARCH}" /opt/fetcher/deep-filter

# The wheels the tool's impersonation needs (curl_cffi and what it imports): unpacked by `_fetch_tool.py wheels`, never by a package manager of
# Python. Each file is downloaded from a host of wheel-pin.json's download_hosts, checked by size and sha256, and its members are checked
# before anything is written. They are used only inside the fetch container, whose only route is the proxy.
COPY wheel-pin.json /opt/fetcher/wheel-pin.json
RUN python3 -I /opt/fetcher/_fetch_tool.py wheels /opt/fetcher/wheel-pin.json

ENV HOME=/tmp \
    LANG=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONHASHSEED=0

COPY . /opt/fetcher/
RUN chmod -R go-w /opt/fetcher \
    && printf '%s\n' "openhora fetcher image" > /etc/openhora-fetcher-image \
    && useradd --system --uid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin fetcher \
    && python3 -I /opt/fetcher/_fetcher_inner.py --result /opt/fetcher/versions.json selfcheck --expect-version "${TOOL_VERSION}" --expect-wheels /opt/fetcher/wheel-pin.json --expect-separator /opt/fetcher/separator-pin.json

LABEL org.openhora.component="fetcher" \
      org.openhora.tool.version="${TOOL_VERSION}" \
      org.openhora.tool.sha256="${TOOL_SHA256}" \
      org.openhora.debian-snapshot="${DEBIAN_SNAPSHOT}" \
      org.openhora.base="debian@sha256:7c7b2c966bc9ee8cedfeef67e0e279108992c77681fa595db4a9d65c06ccc587" \
      org.openhora.definition="${DEFINITION_HASH}"

USER 10001:10001
WORKDIR /scratch
ENTRYPOINT ["python3", "-I", "/opt/fetcher/_fetcher_inner.py"]
