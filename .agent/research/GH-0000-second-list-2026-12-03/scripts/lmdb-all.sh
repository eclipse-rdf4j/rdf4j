#!/bin/zsh
# usage: lmdb-all.sh <run.sh|base.sh> <prefix> [first-chunk]  -> whole core/sail/lmdb module in chunks under the 30 min fork limit
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-cTQwsR/5efc50c3-5be9-4458-98c4-1765aa8455ee/scratchpad
runner=$1; prefix=$2; first=${3:-1}
T='(Test|Tests|TestCase)\.class'
chunks=(
"%regex[.*sail/lmdb/evaluation/Lmdb[A-M][^/]*$T], %regex[.*sail/lmdb/evaluation/LmdbN[^a][^/]*$T], %regex[.*sail/lmdb/evaluation/LmdbNative[A-J][^/]*$T]"
"%regex[.*sail/lmdb/evaluation/LmdbNative[K-Z][^/]*$T], %regex[.*sail/lmdb/evaluation/Lmdb[O-Z][^/]*$T]"
"%regex[.*sail/lmdb/evaluation/[^L][^/]*$T], %regex[.*sail/lmdb/evaluation/L[^m][^/]*$T], %regex[.*sail/lmdb/evaluation/[^/]*/.*$T]"
"%regex[.*sail/lmdb/Lmdb[A-F][^/]*$T]"
"%regex[.*sail/lmdb/Lmdb[G-O][^/]*$T]"
"%regex[.*sail/lmdb/Lmdb[P-R][^/]*$T]"
"%regex[.*sail/lmdb/Lmdb[S-Z][^/]*$T], %regex[.*sail/lmdb/[^L/][^/]*$T], %regex[.*sail/lmdb/L[^m][^/]*$T]"
"%regex[.*sail/lmdb/(benchmark|bulk|frontier|estimate|estimation|csf|inlined|factor|config|model|valueoverlay)/.*$T], %regex[.*query/algebra/.*$T]"
)
for i in {$first..${#chunks}}; do
  $S/$runner $prefix-c$i core/sail/lmdb rdf4j-sail-lmdb "${chunks[$i]}" > $S/$prefix-c$i.summary 2>&1
  echo "chunk $i: $(head -1 $S/$prefix-c$i.summary) $(grep -c 'timeout\|The forked VM terminated\|Crashed tests' $S/$prefix-c$i.log) fork-problems" >> $S/$prefix.progress
done
cat $S/$prefix-c*.fail | sort -u > $S/$prefix.fail
cat $S/$prefix-c*.count | awk '{t+=$2; r+=$4} END {print "total", t, "red", r}' > $S/$prefix.count
echo done >> $S/$prefix.progress
