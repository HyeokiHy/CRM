import java.io.*;
import java.lang.instrument.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/**
 * 실행된 소스 줄을 기록하는 자바 에이전트. 옵션: 포트,패키지
 * 접속하면 @Async 작업이 모두 끝나기를 기다린 뒤, 지난 접속 이후 실행된 줄을 JSON으로 보내고 초기화한다.
 * JaCoCo는 호출한 메서드에서 예외가 나면 부른 쪽을 실행되지 않은 것으로 남겨 쓰지 않는다.
 */
public class LineAgent implements ClassFileTransformer {
    static volatile Map<String, Set<Integer>> ran = new ConcurrentHashMap<>();
    static final Map<String, Set<Integer>> all = new ConcurrentHashMap<>();
    static final String ASYNC = "org/springframework/aop/interceptor/AsyncExecutionAspectSupport";
    static final AtomicInteger pending = new AtomicInteger();
    final String pkg;
    LineAgent(String pkg) { this.pkg = pkg.replace('.', '/') + "/"; }

    public static void hit(String file, int line) { ran.computeIfAbsent(file, k -> ConcurrentHashMap.newKeySet()).add(line); }

    /** 스프링이 @Async 작업을 실행기에 넘길 때 불린다. 대기 중인 작업도 세야 하므로 넘기는 순간부터 센다. */
    public static Callable<Object> track(Callable<Object> task) {
        pending.incrementAndGet();
        return () -> { try { return task.call(); } finally { pending.decrementAndGet(); } };
    }

    static boolean settled() throws InterruptedException {
        for (int i = 0; i < 1000; i++) { if (pending.get() == 0) return true; Thread.sleep(10); }
        return false;
    }

    public static void premain(String opt, Instrumentation inst) throws Exception {
        String[] o = opt.split(",");
        ServerSocket server = new ServerSocket(Integer.parseInt(o[0]), 50, InetAddress.getLoopbackAddress());
        inst.addTransformer(new LineAgent(o[1]));
        Thread t = new Thread(() -> {
            while (true) try (Socket s = server.accept()) {
                if (!settled()) { s.getOutputStream().write("{\"error\":\"비동기 작업이 10초 안에 끝나지 않았습니다\"}".getBytes(StandardCharsets.UTF_8)); continue; }
                var last = ran; ran = new ConcurrentHashMap<>();
                s.getOutputStream().write(("{\"ran\":" + json(last) + ",\"lines\":" + json(all) + "}").getBytes(StandardCharsets.UTF_8));
            } catch (IOException | InterruptedException e) { e.printStackTrace(); }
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
        if (ASYNC.equals(name)) return trackAsync(b);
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

    static byte[] trackAsync(byte[] b) {
        ClassNode n = new ClassNode();
        new ClassReader(b).accept(n, 0);
        int found = 0;
        for (MethodNode m : n.methods)
            if (m.name.equals("doSubmit") && m.desc.startsWith("(Ljava/util/concurrent/Callable;")) {
                InsnList add = new InsnList();
                add.add(new VarInsnNode(Opcodes.ALOAD, 1));
                add.add(new MethodInsnNode(Opcodes.INVOKESTATIC, "LineAgent", "track", "(Ljava/util/concurrent/Callable;)Ljava/util/concurrent/Callable;"));
                add.add(new VarInsnNode(Opcodes.ASTORE, 1));
                m.instructions.insert(add);
                found++;
            }
        if (found == 0) {
            System.err.println("스프링의 @Async 실행 지점을 찾지 못해 비동기 기록을 믿을 수 없습니다.");
            Runtime.getRuntime().halt(3);
        }
        ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        n.accept(w);
        return w.toByteArray();
    }
}
