# syntax=docker/dockerfile:1
ARG DASAR=node:24-trixie-slim@sha256:fc3d17e5f2086c620cceb5410af6a7b1e44e6e3079865fbd991101784c896fe6
FROM --platform=$BUILDPLATFORM $DASAR AS pembangun
WORKDIR /sumber
RUN apt-get update && apt-get install -y --no-install-recommends g++ \
    && rm -rf /var/lib/apt/lists/*
COPY native_cli/mohede_*.hpp native_cli/mohede_main.cpp ./native_cli/
COPY mohede/lumbung.hpp ./mohede/
ARG BUILDARCH
ARG TARGETARCH
RUN set -eu; \
    cxx=g++; \
    if [ "$BUILDARCH" != "$TARGETARCH" ]; then \
        case "$TARGETARCH" in \
            arm64) cxx=aarch64-linux-gnu-g++; paket=g++-aarch64-linux-gnu ;; \
            amd64) cxx=x86_64-linux-gnu-g++; paket=g++-x86-64-linux-gnu ;; \
            *) echo "Target belum didukung: $TARGETARCH" >&2; exit 1 ;; \
        esac; \
        apt-get update; apt-get install -y --no-install-recommends "$paket"; \
    fi; \
    "$cxx" -O3 -std=c++23 -pthread -s native_cli/mohede_main.cpp -o /usr/local/bin/mohede

FROM $DASAR
LABEL org.opencontainers.image.title="Mohede" \
      org.opencontainers.image.description="Bahasa pemrograman Indonesia. Jalankan .mhd dan kompilasi ke ES2022 tanpa Python." \
      org.opencontainers.image.version="3.4.0" \
      org.opencontainers.image.source="https://github.com/serput03-art/mohede" \
      org.opencontainers.image.documentation="https://github.com/serput03-art/mohede/blob/main/docs/docker.md"
ENV PATH="/opt/mohede/bin:$PATH" MOHEDE_NO_PYTHON=1 MOHEDE_HEADLESS=1
COPY --from=pembangun /usr/local/bin/mohede /opt/mohede/bin/mohede
COPY peralatan/mandiri.cjs /opt/mohede/peralatan/
COPY mohede_mandiri/kompiler.mhd mohede_mandiri/benih.cjs /opt/mohede/mohede_mandiri/
COPY pustaka/*.mhd /opt/mohede/pustaka/
COPY examples/34_alur.mhd examples/35_tabel.mhd /opt/mohede/examples/
COPY kontainer/halo.mhd /opt/mohede/examples/
WORKDIR /kerja
RUN chown node:node /kerja
USER node
RUN mohede versi | grep -F 'Mohede 3.4.0' \
    && mohede mandiri --uji -o /tmp/dari-vm.cjs \
    && cmp /tmp/dari-vm.cjs /opt/mohede/mohede_mandiri/benih.cjs \
    && mohede mandiri --benih /opt/mohede/examples/halo.mhd -o /tmp/halo.cjs \
    && node /tmp/halo.cjs && rm /tmp/dari-vm.cjs /tmp/halo.cjs
ENTRYPOINT ["/opt/mohede/bin/mohede", "--tanpa-python"]
CMD ["run", "/opt/mohede/examples/halo.mhd"]
