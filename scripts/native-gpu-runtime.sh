#!/bin/bash
# Rebuild HeavyDB's GPU runtime files with native machine code for this GPU (sm_89, RTX 5000 Ada) next to
# the portable PTX. Upstream ships PTX only, so the driver recompiles the whole runtime for each new query.
# Originals are kept in build/QueryEngine/ptx-only/.  Undo: copy them back and restart heavydb.
# Run again after any rebuild of cuda_mapd_rt.fatbin or CudaTableFunctions.a.
set -e
B=/opt/heavydb-build/build; Q=$B/QueryEngine
export PATH=/usr/local/cuda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
source /usr/local/mapd-deps/mapd-deps.sh
MK=$Q/CMakeFiles/QueryEngineCudaTargets.dir/build.make
W=$Q/native; rm -rf $W; mkdir -p $W/rt $W/tf $Q/ptx-only

# Take the exact compile commands CMake generated; change only the target architecture and output path.
cmd() { grep -E 'bin/nvcc ' $MK | grep -e "$1" | sed -E 's/^\s*cd [^&]*&& //; s/-gencode=arch=compute_89,code=compute_89/& -gencode=arch=compute_89,code=sm_89 --maxrregcount=64/'; }
# --maxrregcount=64: HeavyDB's JIT asks for 1024 threads per block, which caps functions at 64 registers.
# Without it the link fails and the server aborts (CUDA error 300, "max regcount of 64").
echo "$(cmd ' -fatbin ') -o $W/cuda_mapd_rt.fatbin" > $W/rt.cmd
cmd ' --lib ' | sed -E "s# -o [^ ]+# -o $W/CudaTableFunctions.a#" > $W/tf.cmd
grep -c 'code=sm_89' $W/rt.cmd $W/tf.cmd

( cd $W/rt && bash $W/rt.cmd > $W/rt.log 2>&1 ) & p1=$!
( cd $W/tf && bash $W/tf.cmd > $W/tf.log 2>&1 ) & p2=$!
wait $p1 || { tail -20 $W/rt.log; exit 1; }
wait $p2 || { tail -20 $W/tf.log; exit 1; }

for f in cuda_mapd_rt.fatbin CudaTableFunctions.a; do
  [ -e $Q/ptx-only/$f ] || cp -p $Q/$f $Q/ptx-only/$f
  cp $W/$f $Q/$f
done
ls -la $Q/ptx-only $W/*.fatbin $W/*.a
echo NATIVE_OK
