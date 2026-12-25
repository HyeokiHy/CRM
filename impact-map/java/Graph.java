import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.io.File;
import java.nio.file.*;
import java.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.tools.*;

/** 소스를 JDK 컴파일러로 해석해 타입·메서드·호출 관계를 JSON으로 출력한다. args: 소스폴더 클래스패스 */
public class Graph {
    static final Set<String> VERBS = Set.of("Get", "Post", "Put", "Patch", "Delete");
    static List<String> types = new ArrayList<>(), methods = new ArrayList<>();
    static Set<String> edges = new LinkedHashSet<>();
    static Map<String, List<TypeMirror>> published = new LinkedHashMap<>(), listeners = new LinkedHashMap<>();
    static Set<String> project = new HashSet<>();
    static Trees trees;
    static javax.lang.model.util.Types typeUtil;
    static javax.lang.model.util.Elements elements;

    public static void main(String[] a) throws Exception {
        Path root = Path.of(a[0]).toAbsolutePath();
        List<File> files;
        try (var s = Files.walk(root)) { files = s.filter(p -> p.toString().endsWith(".java")).sorted().map(Path::toFile).toList(); }
        JavaCompiler c = ToolProvider.getSystemJavaCompiler();
        var diags = new DiagnosticCollector<JavaFileObject>();
        var fm = c.getStandardFileManager(null, null, null);
        JavacTask task = (JavacTask) c.getTask(null, fm, diags, List.of("-proc:none", "-cp", a[1]), null, fm.getJavaFileObjectsFromFiles(files));
        List<CompilationUnitTree> units = new ArrayList<>();
        task.parse().forEach(units::add);
        task.analyze();
        for (var d : diags.getDiagnostics())
            if (d.getKind() == Diagnostic.Kind.ERROR) { System.err.println(d); System.exit(2); }
        trees = Trees.instance(task);
        typeUtil = task.getTypes();
        elements = task.getElements();
        for (var u : units) new TreePathScanner<Void, Void>() {
            public Void visitClass(ClassTree t, Void v) {
                if (trees.getElement(getCurrentPath()) instanceof TypeElement e) project.add(name(e));
                return super.visitClass(t, v);
            }
        }.scan(u, null);
        for (var u : units) new Scan(u, root).scan(u, null);
        // 이벤트는 직접 호출이 없으므로 발행한 타입과 받는 타입을 맞춰 잇는다
        published.forEach((from, sent) -> listeners.forEach((to, wanted) -> {
            if (sent.stream().anyMatch(s -> wanted.stream().anyMatch(w -> typeUtil.isAssignable(s, w))))
                edges.add("[" + q(from) + "," + q(to) + "," + q("event") + "]");
        }));
        System.out.println("{\"types\":[" + String.join(",", types) + "],\"methods\":[" + String.join(",", methods)
            + "],\"edges\":[" + String.join(",", edges) + "]}");
    }

    static String name(TypeElement e) { return e.getQualifiedName().length() > 0 ? e.getQualifiedName().toString() : e.toString(); }
    static String id(ExecutableElement m) {
        List<String> ps = new ArrayList<>();
        for (var p : m.getParameters()) { String s = typeUtil.erasure(p.asType()).toString(); ps.add(s.substring(s.lastIndexOf('.') + 1)); }
        return name((TypeElement) m.getEnclosingElement()) + "#" + m.getSimpleName() + "(" + String.join(",", ps) + ")";
    }
    /** 주석의 첫 문단을 지도 설명으로 쓴다. */
    static String doc(Element e) {
        String d = elements.getDocComment(e);
        return d == null ? "" : d.strip().split("\\n\\s*(@|\\n)", 2)[0].replaceAll("<[^>]*>|\\{@\\w+ ([^}]*)\\}", "$1").replaceAll("\\s+", " ");
    }
    static String q(String s) { return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", " ") + "\""; }

    static class Scan extends TreePathScanner<Void, Void> {
        final CompilationUnitTree u; final String file; final LineMap lines; final SourcePositions pos = trees.getSourcePositions();
        final Deque<String> cls = new ArrayDeque<>(), base = new ArrayDeque<>();
        String method; boolean rejects;
        Scan(CompilationUnitTree u, Path root) { this.u = u; file = root.relativize(Path.of(u.getSourceFile().toUri())).toString().replace('\\', '/'); lines = u.getLineMap(); }
        long start(Tree t) { return lines.getLineNumber(pos.getStartPosition(u, t)); }
        long end(Tree t) { return lines.getLineNumber(Math.max(0, pos.getEndPosition(u, t) - 1)); }
        void edge(String to, String kind) {
            String from = method != null ? method : cls.peek();
            if (from != null && !from.equals(to)) edges.add("[" + q(from) + "," + q(to) + "," + q(kind) + "]");
        }
        void typeRef(TypeMirror t) {
            if (t instanceof DeclaredType d && d.asElement() instanceof TypeElement e) {
                if (project.contains(name(e)) && !name(e).equals(cls.peek())) edge(name(e), "type");
                d.getTypeArguments().forEach(this::typeRef);
            }
        }
        static String path(AnnotationTree a) {
            for (var x : a.getArguments()) {
                Tree val = x;
                if (x instanceof AssignmentTree as) { if (!Set.of("value", "path").contains(as.getVariable().toString())) continue; val = as.getExpression(); }
                if (val instanceof LiteralTree l) return String.valueOf(l.getValue());
            }
            return "";
        }
        public Void visitClass(ClassTree t, Void v) {
            TypeElement e = (TypeElement) trees.getElement(getCurrentPath());
            if (e == null || t.getSimpleName().isEmpty()) return super.visitClass(t, v); // 익명 클래스는 감싼 메서드에 포함
            String outer = method; method = null;
            List<String> ann = new ArrayList<>(); String b = "", table = "";
            for (var a : t.getModifiers().getAnnotations()) {
                String n = a.getAnnotationType().toString(); ann.add(q(n));
                if (n.equals("RequestMapping")) b = path(a);
                if (n.equals("Table")) for (var x : a.getArguments())
                    if (x instanceof AssignmentTree as && as.getVariable().toString().equals("name") && as.getExpression() instanceof LiteralTree l) table = "" + l.getValue();
            }
            String entity = "";
            for (var i : e.getInterfaces())
                if (i instanceof DeclaredType d && d.asElement().getSimpleName().toString().endsWith("Repository") && !d.getTypeArguments().isEmpty()) entity = d.getTypeArguments().get(0).toString();
            types.add("{\"id\":" + q(name(e)) + ",\"file\":" + q(file) + ",\"start\":" + start(t) + ",\"end\":" + end(t) + ",\"kind\":" + q(t.getKind().name())
                + ",\"ann\":[" + String.join(",", ann) + "],\"table\":" + q(table) + ",\"entity\":" + q(entity) + ",\"doc\":" + q(doc(e)) + "}");
            cls.push(name(e)); base.push(b);
            super.visitClass(t, v);
            cls.pop(); base.pop(); method = outer;
            return null;
        }
        public Void visitMethod(MethodTree t, Void v) {
            ExecutableElement e = (ExecutableElement) trees.getElement(getCurrentPath());
            if (e == null || pos.getEndPosition(u, t) < 0 || (t.getName().contentEquals("<init>") && start(t) == start(getCurrentPath().getParentPath().getLeaf()))) return null; // 암묵 생성자
            String http = "";
            for (var a : t.getModifiers().getAnnotations()) {
                String n = a.getAnnotationType().toString();
                if (n.endsWith("EventListener") && !e.getParameters().isEmpty())
                    listeners.computeIfAbsent(id(e), k -> new ArrayList<>()).add(e.getParameters().get(0).asType());
                if (n.endsWith("Mapping") && VERBS.contains(n.replace("Mapping", ""))) http = n.replace("Mapping", "").toUpperCase() + " " + base.peek() + path(a);
            }
            String outer = method; boolean r = rejects;
            method = id(e); rejects = false;
            super.visitMethod(t, v);
            methods.add("{\"id\":" + q(method) + ",\"cls\":" + q(cls.peek()) + ",\"name\":" + q(t.getName().toString()) + ",\"file\":" + q(file)
                + ",\"start\":" + start(t) + ",\"end\":" + end(t) + ",\"public\":" + e.getModifiers().contains(Modifier.PUBLIC)
                + ",\"rejects\":" + rejects + ",\"abstract\":" + (t.getBody() == null) + ",\"http\":" + q(http) + ",\"doc\":" + q(doc(e)) + "}");
            method = outer; rejects = r;
            return null;
        }
        void call(Element el, TypeMirror recv) {
            if (!(el instanceof ExecutableElement m) || !(m.getEnclosingElement() instanceof TypeElement owner)) return;
            if (project.contains(name(owner))) edge(id(m), "call");
            else if (recv instanceof DeclaredType d && d.asElement() instanceof TypeElement r && project.contains(name(r)))
                edge(name(r) + "#" + m.getSimpleName() + "()", "inherited"); // 예: JpaRepository.save
        }
        TypeMirror type(Tree t) { return trees.getTypeMirror(new TreePath(getCurrentPath(), t)); }
        public Void visitMethodInvocation(MethodInvocationTree t, Void v) {
            TypeMirror recv = t.getMethodSelect() instanceof MemberSelectTree s ? trees.getTypeMirror(new TreePath(new TreePath(getCurrentPath(), s), s.getExpression())) : null;
            Element target = trees.getElement(getCurrentPath());
            call(target, recv);
            if (target != null && target.getSimpleName().contentEquals("publishEvent") && method != null && !t.getArguments().isEmpty())
                published.computeIfAbsent(method, k -> new ArrayList<>()).add(type(t.getArguments().get(0)));
            return super.visitMethodInvocation(t, v);
        }
        public Void visitMemberReference(MemberReferenceTree t, Void v) { call(trees.getElement(getCurrentPath()), type(t.getQualifierExpression())); return super.visitMemberReference(t, v); }
        public Void visitNewClass(NewClassTree t, Void v) {
            if (t.getIdentifier().toString().endsWith("Exception")) rejects = true;
            call(trees.getElement(getCurrentPath()), null);
            return super.visitNewClass(t, v);
        }
        void ref(Tree t) {
            Element e = trees.getElement(getCurrentPath());
            if (e instanceof TypeElement te) typeRef(te.asType());
            else if (e instanceof VariableElement ve && ve.getEnclosingElement() instanceof TypeElement o && project.contains(name(o)) && !name(o).equals(cls.peek())) edge(name(o), "field");
        }
        public Void visitIdentifier(IdentifierTree t, Void v) { ref(t); return super.visitIdentifier(t, v); }
        public Void visitMemberSelect(MemberSelectTree t, Void v) { ref(t); return super.visitMemberSelect(t, v); }
        public Void visitImport(ImportTree t, Void v) { return null; }
    }
}
