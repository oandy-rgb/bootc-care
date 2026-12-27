# 只有工具的小映像，用 COPY --from 裝進任何 Fedora 系的 bootc 映像。
#   /tools      診斷工具、AI skill、Cockpit 頁面
#   /bootguard  開機失敗自動退版（選用）
FROM registry.fedoraproject.org/fedora:45 AS bootguard
ARG BOOTGUARD_COMMIT=a1a28e2a9dc0c40b9a08680b6b2ba8fad359a29f
RUN dnf install -y cargo gcc make git glibc-static patch zstd gzip
RUN git init -q /src && cd /src && \
    git fetch -q --depth 1 https://github.com/agenticlinux/agenticlinux.git "$BOOTGUARD_COMMIT" && \
    git checkout -q FETCH_HEAD
WORKDIR /src/bootguard
COPY patches /patches
RUN for p in /patches/*.patch; do patch -p1 < "$p" || exit 1; done
# 靜態連結，才不會綁定某一版 Fedora 的 glibc。
ENV CARGO_BUILD_TARGET=x86_64-unknown-linux-gnu RUSTFLAGS="-C target-feature=+crt-static"
RUN cargo test --locked && cargo build --release --locked && \
    install -D "target/$CARGO_BUILD_TARGET/release/bootguard" target/release/bootguard && \
    make install DESTDIR=/out && \
    install -D -m 0644 LICENSE /out/usr/share/licenses/bootguard/LICENSE
COPY files/usr/lib/bootguard /out/usr/lib/bootguard

FROM scratch
LABEL org.opencontainers.image.title="bootc-care" \
      org.opencontainers.image.description="Diagnostics, AI skill, Cockpit page and optional automatic rollback for bootc desktops" \
      org.opencontainers.image.licenses="Apache-2.0"
COPY files/etc /tools/etc
COPY files/usr/bin /tools/usr/bin
COPY files/usr/libexec /tools/usr/libexec
COPY files/usr/share /tools/usr/share
COPY LICENSE /tools/usr/share/licenses/bootc-care/LICENSE
COPY --from=bootguard /out /bootguard
