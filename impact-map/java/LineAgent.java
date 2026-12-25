import java.io.*;
import java.lang.instrument.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/**
 * 실행된 소스 줄을 기록하는 자바 에이전트. 옵션: 포트,패키지
 * 접속하면 지난 접속 이후 실행된 줄을 JSON으로 보내고 초기화한다.
 * JaCoCo는 호출한 메서드에서 예외가 나면 부른 쪽을 실행되지 않은 것으로 남겨 쓰지 않는다.
 */
public class LineAgent implements ClassFileTransformer {
    static volatile Map<String, Set<Integer>> ran = new ConcurrentHashMap<>();
    static final Map<String, Set<Integer>> all = new ConcurrentHashMap<>();
    final String pkg;
    LineAgent(String pkg) { this.pkg = pkg.replace('.', '/') + "/"; }

    public static void hit(String file, int line) { ran.computeIfAbsent(file, k -> ConcurrentHashMap.newKeySet()).add(line); }

    public static void premain(String opt, Instrumentation inst) throws Exception {
        String[] o = opt.split(",");
        ServerSocket server = new ServerSocket(Integer.parseInt(o[0]), 50, InetAddress.getLoopbackAddress());
        inst.addTransformer(new LineAgent(o[1]));
        Thread t = new Thread(() -> {
            while (true) try (Socket s = server.accept()) {
                var last = ran; ran = new ConcurrentHashMap<>();
                s.getOutputStream().write(("{\"ran\":" + json(last) + ",\"lines\":" + json(all) + "}").getBytes(StandardCharsets.UTF_8));
            } catch (IOException e) { e.printStackTrace(); }
        }, "line-agent");
        t.setDaemon(true);
        t.start();
    }

    static String json(Map<String, Set<Integer>> m) {
        List<String> r = new ArrayList<>();
        new TreeMap<>(m).forEach((k, v) -> r.add("\"" + k + "\":" + new TreeSet<>(v)));
        return "{" + String.join(",", r) + "}";
    }

    @Override public byte[] transform(ClassLoader l, String name, Class<?> c, ProtectionDomain d, byte[] b) {
        if (name == null || !name.startsWith(pkg) || name.contains("$$")) return null; // $$: 스프링·하이버네이트가 만든 프록시
        try {
            ClassReader r = new ClassReader(b);
            ClassNode n = new ClassNode();
            r.accept(n, 0);
            if (n.sourceFile == null) return null;
            String file = name.substring(0, name.lastIndexOf('/') + 1) + n.sourceFile;
            for (MethodNode m : n.methods)
                for (AbstractInsnNode i : m.instructions.toArray()) {
                    if (!(i instanceof LineNumberNode ln)) continue;
                    AbstractInsnNode at = i;
                    while (at != null && at.getOpcode() < 0) at = at.getNext();
                    if (at == null) continue;
                    InsnList add = new InsnList();
                    add.add(new LdcInsnNode(file));
                    add.add(new LdcInsnNode(ln.line));
                    add.add(new MethodInsnNode(Opcodes.INVOKESTATIC, "LineAgent", "hit", "(Ljava/lang/String;I)V"));
                    if (at.getOpcode() == Opcodes.NEW) m.instructions.insert(at, add); // NEW 앞 라벨은 스택맵이 참조한다
                    else m.instructions.insertBefore(at, add);
                    all.computeIfAbsent(file, k -> ConcurrentHashMap.newKeySet()).add(ln.line);
                }
            ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
            n.accept(w);
            return w.toByteArray();
        } catch (Throwable t) {
            t.printStackTrace();
            Runtime.getRuntime().halt(3); // 기록이 빠진 지도를 만들지 않는다
            return null;
        }
    }
}
