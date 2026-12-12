#!/usr/bin/env bash
# Builds the host tools LineageOS's extract-utils needs to unpack Motorola stock firmware, from
# the source tree's own copies, into <tree>/out/host-tools (outside the source folders):
#   lz4         external/lz4 (recovery images)
#   fsck.erofs  external/erofs-utils (EROFS partitions); plain gcc, so no Soong analysis needed
#   protoc      external/protobuf + external/abseil-cpp (CMake)
#   pyprotobuf  the pure-Python protobuf runtime with its generated parts, for
#               lineage/scripts/carriersettings-extractor
# Then prints the environment to run a device tree's extract-files.py with.
# Usage: build-host-tools.sh <tree>     Runs at low priority on two cores (JOBS to change).
set -euo pipefail

tree=$(realpath "${1:?usage: build-host-tools.sh <tree>}")
T=$tree/out/host-tools
jobs=${JOBS:-2}
run() { nice -n 19 "$@"; }
mkdir -p "$T"

# lz4: built from a copy, so external/ stays clean.
rm -rf "$T/lz4"
cp -r "$tree/external/lz4" "$T/lz4"
run make -s -C "$T/lz4" -j"$jobs" lib lz4

# fsck.erofs, with the flags from external/erofs-utils/Android.bp (minus Android-only ones).
S=$tree/external/erofs-utils
E=$T/erofs
rm -rf "$E" && mkdir -p "$E"
printf '#define PACKAGE_VERSION "%s"\n' "$(sed -n 1p "$S/VERSION")" > "$E/erofs-utils-version.h"
echo '#include <sys/sysmacros.h>' > "$E/config.h"
mapfile -t srcs < <(ls "$S"/lib/*.c "$S"/fsck/*.c | grep -vE 'compressor_libdeflate|compressor_libzstd')
run gcc -O2 -w -include "$E/erofs-utils-version.h" -include "$E/config.h" \
    -I"$E" -I"$S/include" -I"$T/lz4/lib" \
    -D_GNU_SOURCE -DHAVE_FALLOCATE -DHAVE_LINUX_TYPES_H -DLZ4_ENABLED -DLZ4HC_ENABLED \
    -DHAVE_MEMRCHR -DHAVE_SYS_IOCTL_H -DHAVE_LLISTXATTR -DHAVE_LGETXATTR -D_FILE_OFFSET_BITS=64 \
    -DEROFS_MAX_BLOCK_SIZE=16384 -DHAVE_UTIMENSAT -DHAVE_UNISTD_H -DHAVE_SYSCONF -DEROFS_MT_ENABLED \
    -o "$E/fsck.erofs" "${srcs[@]}" "$T/lz4/lib/liblz4.a" -lpthread

# protoc. upb stays on: protoc's Rust generator includes its headers.
B=$T/protobuf
mkdir -p "$B"
run cmake -S "$tree/external/protobuf" -B "$B" -DCMAKE_BUILD_TYPE=Release \
    -Dprotobuf_BUILD_TESTS=OFF -Dprotobuf_BUILD_CONFORMANCE=OFF -Dprotobuf_BUILD_LIBUPB=ON \
    -Dprotobuf_ABSL_PROVIDER=module -DABSL_ROOT_DIR="$tree/external/abseil-cpp" \
    -DABSL_PROPAGATE_CXX_STD=ON > /dev/null
run cmake --build "$B" --target protoc -j"$jobs"

# Python runtime: the source plus what Bazel would generate for it.
P=$T/pyprotobuf
rm -rf "$P" && mkdir -p "$P"
cp -r "$tree/external/protobuf/python/google" "$P/"
(cd "$tree/external/protobuf/src" &&
    "$B/protoc" --python_out="$P" google/protobuf/{descriptor,any,api,duration,empty,field_mask,source_context,struct,timestamp,type,wrappers}.proto google/protobuf/compiler/plugin.proto &&
    "$B/protoc" --edition_defaults_out="$T/python-edition-defaults.bin" \
        --edition_defaults_minimum=PROTO2 --edition_defaults_maximum=2024 google/protobuf/descriptor.proto)
python3 -I - "$T/python-edition-defaults.bin" "$P/google/protobuf/internal/python_edition_defaults.py" <<'EOF'
import sys
data = open(sys.argv[1], "rb").read()
open(sys.argv[2], "w").write('"""FeatureSetDefaults for the pure Python runtime (protoc --edition_defaults_out)."""\n'
                             f"_PROTOBUF_INTERNAL_PYTHON_EDITION_DEFAULTS = {data!r}\n")
EOF

# The carrier settings extractor's own modules, if that repo is in the tree.
C=$tree/lineage/scripts/carriersettings-extractor
if [[ -d $C ]]; then
    (cd "$C" && "$B/protoc" --python_out=. carrierId.proto carrier_list.proto carrier_settings.proto)
fi

cat <<EOF
build-host-tools: done. Extract with:
  export TMPDIR=$tree/out/extract-tmp PATH=$E:$T/lz4:$B:\$PATH
  export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python PYTHONPATH=$tree/tools/extract-utils:$P
  mkdir -p \$TMPDIR; cd $tree/device/<vendor>/<codename> && python3 ./extract-files.py <stock firmware>
EOF
