#!/bin/bash
# Make the kit: one archive with the built programs, the data and the scripts. Run on the laptop, WSL Ubuntu-24.04, root.
# Usage: pack.sh [OUTPUT_DIR]      default: this folder's "out"
set -e -o pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; SCRIPTS=$HERE/../scripts
B=/opt/heavydb-cugeo-pr1115; CUGEO=/opt/cugeo/build; DATA=/opt/cugeo/data/overture-2026-12-16-nymetro
OUT=${1:-$HERE/out}; W=/opt/kit-build; K=$W/heavydb-cugeo-kit
rm -rf $W && mkdir -p $K/{heavydb/{bin,QueryEngine/Utils,ThirdParty},cugeo,data,source,scripts/{cugeo,heavydb-cugeo/{demo,pr1115}}} "$OUT"

# HeavyDB, with the files it reads at run time
cp $B/build/bin/{heavydb,initheavy,heavysql,*.jar} $K/heavydb/bin/
strip $K/heavydb/bin/{heavydb,initheavy,heavysql}
cp $B/build/QueryEngine/{*.bc,ExtensionFunctions.ast,heavydbTypes.h,cuda_mapd_rt.fatbin,CudaTableFunctions.a} $K/heavydb/QueryEngine/
cp $B/build/QueryEngine/Utils/* $K/heavydb/QueryEngine/Utils/
cp -r $B/build/ThirdParty/{gdal,proj,geo_samples} $K/heavydb/ThirdParty/
mkdir -p $K/heavydb/{Catalog/SystemDashboards,geos}
cp -L /usr/local/mapd-deps/lib/{libgeos_c.so,libgeos.so.*.*} $K/heavydb/geos/   # plain HeavyDB's ST_Buffer and ST_Intersection load it
cp -r $B/build/Catalog/SystemDashboards/DashboardContent $K/heavydb/Catalog/SystemDashboards/

# cuGeo's library, looking for its own libraries beside it
# Built from the same source for Ada and Blackwell (architectures 89;120): one for Ada alone needs 16 minutes of compiling at its first use on Blackwell.
cp -L /opt/cugeo/build-ada-blackwell/libcugeo_geometry_cuda.so $CUGEO/env/lib/{libcudart.so.13,libstdc++.so.6,libgcc_s.so.1} $K/cugeo/
patchelf --force-rpath --set-rpath '$ORIGIN' $K/cugeo/libcugeo_geometry_cuda.so

cp $DATA/*.parquet $K/data/
cp -r "$SCRIPTS"/cugeo/{heavy_client,heavy_cugeo.py,get_overture.py,load_overture.py} $K/scripts/cugeo/
cp "$SCRIPTS"/heavydb-cugeo/demo/demo.{py,html} $K/scripts/heavydb-cugeo/demo/
cp "$SCRIPTS"/heavydb-cugeo/pr1115/check_scale.py $K/scripts/heavydb-cugeo/pr1115/
cp "$HERE"/{README.md,requirements.txt,*.sh,*.py} $K/
rm $K/pack.sh
# Image search: the finished fingerprints and picture, not the image model or the raw scene
IS=/opt/geonemo-search/data; SAFE=$(ls -d $IS/scenes/*.SAFE); T=$(cd "$SAFE" && ls GRANULE/*/MTD_TL.xml)
mkdir -p $K/image-search/demo $K/data/image-search/{store/parts,scene/$(dirname "$T")}
cp "$HERE"/../image-search/{tiles.py,score.py,judge.py,sites.json} $K/image-search/
# The page's files. Not speed-facts.json: it holds this laptop's times, and image-demo.sh speed makes it on the other machine.
cp "$HERE"/../image-search/demo/{engine,queries,server,prepare,prepare_use_cases,speed,measure_speed,check_demo,check_how,check_cases,check_speed}.py $K/image-search/demo/
cp "$HERE"/../image-search/demo/{page.html,{how,cases,speed,sources}.js,{theme,how,cases,speed}.css,examples.json,facts.json,use-cases.json,sources.json} $K/image-search/demo/
# The times in "Pick your parts" are written in the page, so say whose they are
sed -i 's|and what we saw here\.</p>|and what we saw. The times are from the laptop this demo was built on.</p>|' $K/image-search/demo/page.html
grep -q 'The times are from the laptop' $K/image-search/demo/page.html || { echo "page.html: the sentence about the times has changed"; exit 1; }
# The land use questions: the outlines, the known sites and the test results that the page quotes. Not the unused bridge and infrastructure data.
mkdir -p $K/image-search/use-cases/overture
cp "$HERE"/../image-search/use-cases/{outlines.py,test_kinds.py,known_sites.json,results.json,results-outlines.json} $K/image-search/use-cases/
cp "$HERE"/../image-search/use-cases/overture/land_use.parquet $K/image-search/use-cases/overture/
cp "$HERE"/../image-search/DATA-SOURCES.md $K/image-search/; cp $IS/use-cases/big.npy $K/data/image-search/
cp -r $IS/variant-128-64/vectors/sentinel2/. $K/data/image-search/store/
cp $IS/scene_rgb.npy $K/data/image-search/; cp "$SAFE/$T" $K/data/image-search/scene/$T; cp "$SAFE/MTD_MSIL2A.xml" $K/data/image-search/scene/
[ ! -f "$HERE/laptop-results.json" ] || cp "$HERE/laptop-results.json" $K/

# The source of this HeavyDB, as a patch on the pull request, for a build elsewhere
cd $B/heavydb
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "the HeavyDB source has uncommitted changes"; exit 1; }
git format-patch -q -o $K/source pr1115..HEAD
{ echo "HeavyDB pull request 1115 at $(git rev-parse pr1115)"; echo "plus the patches here, in order (git am), giving $(git rev-parse HEAD)"
  echo "cuGeo at $(git -C /opt/cugeo/src rev-parse HEAD 2>/dev/null || echo d0a34a048af674127f75e24915722771f4b40e98)"
  echo "cmake flags used:"; grep -hE '^(CMAKE_BUILD_TYPE|ENABLE_CUDA|ENABLE_ONLY_ONE_ARCH|PREFER_STATIC_LIBS|ENABLE_TESTS|CMAKE_CXX_COMPILER):' $B/build/CMakeCache.txt; } > $K/source/VERSIONS.txt

find $K -name __pycache__ -prune -exec rm -rf {} +
sed -i 's/\r$//' $K/*.sh $K/*.py; chmod +x $K/*.sh
cd $W && tar -c heavydb-cugeo-kit | gzip -1 > "$OUT/heavydb-cugeo-kit.tar.gz"
cd "$OUT" && sha256sum heavydb-cugeo-kit.tar.gz > heavydb-cugeo-kit.tar.gz.sha256
du -sh $K/* | sort -h; ls -la "$OUT"
echo PACK_OK
