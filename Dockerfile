# syntax=docker/dockerfile:1
ARG DASAR=alpine:3.23@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2
FROM --platform=$BUILDPLATFORM $DASAR AS bangun
RUN apk add --no-cache quickjs=0.20250426-r0
WORKDIR /src
COPY mohede_mandiri/kompiler.mhd mohede_mandiri/benih.cjs ./
COPY pustaka/*.mhd ./pustaka/
COPY tests/mandiri.mhd ./tests/
# Tiga kompilasi nyata. Setelah tahap awal setiap tahap hanya punya pendahulunya.
RUN --network=none set -eu; \
    qjs --std benih.cjs bangun kompiler.mhd -o satu.cjs; \
    cmp satu.cjs benih.cjs; rm benih.cjs; \
    qjs --std satu.cjs bangun kompiler.mhd -o dua.cjs; \
    cmp satu.cjs dua.cjs; rm satu.cjs; \
    qjs --std dua.cjs bangun kompiler.mhd -o mohede.cjs; \
    cmp dua.cjs mohede.cjs; rm dua.cjs; \
    qjs --std mohede.cjs jalan tests/mandiri.mhd

FROM $DASAR
RUN apk add --no-cache quickjs=0.20250426-r0 \
    && addgroup -g 1000 mohede && adduser -D -H -u 1000 -G mohede mohede \
    && mkdir /kerja && chown mohede:mohede /kerja
LABEL org.opencontainers.image.title="Mohede" \
      org.opencontainers.image.description="Kompiler Mohede mandiri di QuickJS. Tanpa Python, C++ atau Node.js." \
      org.opencontainers.image.version="3.4.0-mandiri" \
      org.opencontainers.image.source="https://github.com/serput03-art/mohede" \
      org.opencontainers.image.documentation="https://github.com/serput03-art/mohede/blob/main/docs/docker.md"
COPY --from=bangun /src/kompiler.mhd /src/mohede.cjs /opt/mohede/mohede_mandiri/
COPY --from=bangun /src/pustaka/ /opt/mohede/pustaka/
COPY --from=bangun /src/tests/ /opt/mohede/tests/
COPY examples/34_alur.mhd examples/35_tabel.mhd kontainer/halo.mhd /opt/mohede/examples/
COPY --chmod=755 mohede.sh /usr/local/bin/mohede
WORKDIR /kerja
USER mohede
RUN --network=none mohede versi && mohede jalan /opt/mohede/examples/halo.mhd
ENTRYPOINT ["/usr/local/bin/mohede"]
CMD ["jalan", "/opt/mohede/examples/halo.mhd"]
