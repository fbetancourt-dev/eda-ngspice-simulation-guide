#!/usr/bin/env bash
set -e

APP_DIR="/home/fbetancourt/Applications/fritzing"
SRC_DIR="$APP_DIR/src/fritzing-app"
PARTS_DIR="$APP_DIR/src/fritzing-parts"
BUILD_DIR="$SRC_DIR/build"

echo "=== Updating Fritzing source repositories ==="
if [ -d "$SRC_DIR/.git" ]; then
    echo "Updating fritzing-app..."
    git -C "$SRC_DIR" pull --rebase || true
fi

if [ -d "$PARTS_DIR/.git" ]; then
    echo "Updating fritzing-parts..."
    git -C "$PARTS_DIR" pull --rebase || true
fi

echo "=== Ensuring parts symlink ==="
ln -sfn "$PARTS_DIR" "$SRC_DIR/parts"

echo "=== Configuring out-of-source build with Qt 6.8.3 qmake6 ==="
mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"
/home/fbetancourt/Qt/6.8.3/gcc_64/bin/qmake6 PREFIX=/usr/local \
    QMAKE_RPATHDIR+=/home/fbetancourt/Qt/6.8.3/gcc_64/lib \
    QT+=core5compat \
    "$SRC_DIR/phoenix.pro"

echo "=== Compiling Fritzing ==="
make -j"$(nproc)"

echo "=== Installing Fritzing natively to /usr/local ==="
sudo make install
sudo ln -sfn /usr/local/bin/Fritzing /usr/local/bin/fritzing
sudo ln -sfn "$PARTS_DIR" /usr/local/share/fritzing/parts

echo "=== Ensuring direct application symlink ==="
ln -sfn /usr/local/bin/fritzing "$APP_DIR/fritzing"

echo "=== Fritzing rebuild completed successfully ==="
