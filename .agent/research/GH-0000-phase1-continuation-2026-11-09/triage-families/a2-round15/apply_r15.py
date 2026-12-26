import re,sys
S=sys.argv[1]+'/core/sail/lmdb/src/'
M=S+'main/java/org/eclipse/rdf4j/sail/lmdb/'
open(M+'R15.java','w').write('''// TEMPORARY triage probe
package org.eclipse.rdf4j.sail.lmdb;

import static org.lwjgl.util.lmdb.LMDB.mdb_txn_commit;
import static org.lwjgl.util.lmdb.LMDB.mdb_txn_id;

public final class R15 {
	private R15() {
	}

	static boolean on() {
		return Boolean.getBoolean("r15.trace");
	}

	static String frames(Throwable t, int n) {
		StringBuilder sb = new StringBuilder();
		StackTraceElement[] st = t.getStackTrace();
		for (int i = 0; i < Math.min(st.length, n); i++) {
			sb.append("\\n      at ").append(st[i]);
		}
		return sb.toString();
	}

	public static String describe(Throwable t, int depth) {
		if (t == null) {
			return "null";
		}
		StringBuilder sb = new StringBuilder(t.getClass().getName() + ": " + t.getMessage() + frames(t, 8));
		for (Throwable s : t.getSuppressed()) {
			sb.append("\\n    SUPPRESSED ").append(depth < 4 ? describe(s, depth + 1) : s.toString());
		}
		if (t.getCause() != null && depth < 4) {
			sb.append("\\n    CAUSE ").append(describe(t.getCause(), depth + 1));
		}
		return sb.toString();
	}

	public static void log(String s) {
		if (on()) {
			System.err.println("R15 t=" + System.nanoTime() / 1_000_000L + " thread=" + Thread.currentThread().getName() + " " + s);
		}
	}

	public static void logStack(String s) {
		if (on()) {
			Throwable t = new Throwable();
			StackTraceElement[] st = t.getStackTrace();
			StringBuilder sb = new StringBuilder();
			for (int i = 2; i < Math.min(st.length, 14); i++) {
				sb.append("\\n      at ").append(st[i]);
			}
			log(s + sb);
		}
	}

	public static int commit(String env, long txn) {
		long id = on() ? mdb_txn_id(txn) : -1L;
		int rc = mdb_txn_commit(txn);
		if (on()) {
			logStack("COMMIT env=" + env + " txnId=" + id + " rc=" + rc);
		}
		return rc;
	}
}
''')
def edit(fn,old,new):
    s=open(M+fn).read(); assert old in s,(fn,old[:70]); open(M+fn,'w').write(s.replace(old,new,1))
for f,env in (('ValueStore','VALUE'),('TripleStore','TRIPLE'),('TxnRecordCache','OTHER'),('LmdbUtil','OTHER'),('PersistentSetFactory','OTHER'),('RetirementNativeTransaction','TRIPLE-OR-VALUE-RETIREMENT')):
    p=M+f+'.java'; s=open(p).read(); s=re.sub(r'(?<![A-Za-z_.])mdb_txn_commit\(','R15.commit("%s", '%env,s); open(p,'w').write(s)
edit('ValueStore.java','''			writerStartsInFlight++;
			writerStartOwner = Thread.currentThread();
			nativeMutation = false;''','''			R15.logStack("VS-BEGIN purpose=" + purpose + " resize=" + resize + " mapSize=" + mapSizeBytes());
			writerStartsInFlight++;
			writerStartOwner = Thread.currentThread();
			nativeMutation = false;''')
edit('LmdbUtil.java','''		private MapFullException() {''','''		private MapFullException() {
			R15.logStack("LmdbUtil.MapFullException()");''')
edit('LmdbUtil.java','''		private MapFullException(String message) {''','''		private MapFullException(String message) {
			R15.logStack("LmdbUtil.MapFullException(" + message + ")");''')
edit('TripleStore.java','''		MapFullException() {''','''		MapFullException() {
			R15.logStack("TripleStore.MapFullException()");''')
L='LmdbSailStore.java'
edit(L,'''							} catch (TripleStore.MapFullException | LmdbUtil.MapFullException full) {
								capacity = full;''','''							} catch (TripleStore.MapFullException | LmdbUtil.MapFullException full) {
								R15.log("DOMAIN publish caught capacity failure (inner): " + R15.describe(full, 0) + " autoGrow="
										+ autoGrow + " tripleMapSize=" + tripleStore.mapSizeBytes());
								capacity = full;''')
edit(L,'''				} catch (TripleStore.MapFullException | LmdbUtil.MapFullException full) {
					if (capacity != full) {''','''				} catch (TripleStore.MapFullException | LmdbUtil.MapFullException full) {
					R15.log("DOMAIN outer catch capacity failure: sameAsInner=" + (capacity == full) + " -> " + (capacity != full ? "RETHROW (no grow)" : "continue to grow branch") + " :: " + R15.describe(full, 0));
					if (capacity != full) {''')
edit(L,'''			if (capacity != null) {
				if (firstCapacity == null) {
					firstCapacity = capacity;''','''			if (capacity != null) {
				R15.log("DOMAIN grow-or-rethrow decision: firstCapacity=" + (firstCapacity == null ? "null" : "set") + " autoGrow=" + autoGrow
						+ " capacitySuppressed=" + capacity.getSuppressed().length + " tripleMapSizeBefore=" + tripleStore.mapSizeBytes()
						+ " :: " + R15.describe(capacity, 0));
				if (firstCapacity == null) {
					firstCapacity = capacity;''')
edit(L,'''				if (!autoGrow || capacity.getSuppressed().length != 0) {
					throw firstCapacity;
				}''','''				if (!autoGrow || capacity.getSuppressed().length != 0) {
					R15.log("DOMAIN BRANCH: RETHROW without growth (autoGrow=" + autoGrow + " suppressed=" + capacity.getSuppressed().length + ")");
					throw firstCapacity;
				}''')
edit(L,'''						if (!tripleStore.growMapForEstimatedWrite(tripleStore.mapSizeBytes(), growth)) {
							throw new IOException("Predicate-domain rebuild could not grow the TripleStore map");
						}''','''						long r15Before = tripleStore.mapSizeBytes();
						boolean r15Grown = tripleStore.growMapForEstimatedWrite(r15Before, growth);
						R15.log("DOMAIN growMapForEstimatedWrite result=" + r15Grown + " mapSize " + r15Before + " -> " + tripleStore.mapSizeBytes());
						if (!r15Grown) {
							throw new IOException("Predicate-domain rebuild could not grow the TripleStore map");
						}''')
edit(L,'''			} catch (IOException | RuntimeException problem) {
				failure = problem;
				postReadyStatus = "FAILED: " + problem.getMessage();''','''			} catch (IOException | RuntimeException problem) {
				failure = problem;
				R15.log("POST-READY FAILED terminal cause chain: " + R15.describe(problem, 0));
				postReadyStatus = "FAILED: " + problem.getMessage();''')
T=S+'test/java/org/eclipse/rdf4j/sail/lmdb/LmdbRdfTermDomainStartupCapacityTest.java'
s=open(T).read()
m=re.search(r'\nclass LmdbRdfTermDomainStartupCapacityTest \{\n',s)
assert m
s=s[:m.end()]+'	static {\n		System.setProperty("r15.trace", "true");\n	}\n'+s[m.end():]
c='''		long predicateId;
		long objectId;
		LmdbStore store = new LmdbStore(directory.toFile(), config(requestedBytes));
		store.init();'''
assert c in s
s=s.replace(c,'		R15.log("MARK TEST B start requestedBytes=" + requestedBytes);\n'+c,1)
open(T,'w').write(s)
