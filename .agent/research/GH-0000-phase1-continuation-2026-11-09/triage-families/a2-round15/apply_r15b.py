import sys
T=sys.argv[1]+'/core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbRdfTermDomainStartupCapacityTest.java'
s=open(T).read()
s=s.replace('import org.junit.jupiter.api.Test;','import org.junit.jupiter.api.AfterEach;\nimport org.junit.jupiter.api.BeforeEach;\nimport org.junit.jupiter.api.Test;\nimport org.junit.jupiter.api.TestInfo;',1)
a='	static {\n		System.setProperty("r15.trace", "true");\n	}\n'
assert a in s
s=s.replace(a,a+'''	@BeforeEach
	void r15Start(TestInfo info) {
		R15.log("MARK START " + info.getTestMethod().get().getName() + " " + info.getDisplayName());
	}

	@AfterEach
	void r15End(TestInfo info) {
		R15.log("MARK END " + info.getTestMethod().get().getName() + " " + info.getDisplayName());
	}
''',1)
open(T,'w').write(s)
