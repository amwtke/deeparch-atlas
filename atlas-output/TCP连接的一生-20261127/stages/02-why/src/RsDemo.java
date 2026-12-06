import java.util.ArrayDeque;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow.Processor;
import java.util.concurrent.Flow.Publisher;
import java.util.concurrent.Flow.Subscriber;
import java.util.concurrent.Flow.Subscription;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Reactive Streams 的小演示，用的是 JDK 自带的 java.util.concurrent.Flow 里的三个接口。
 * 上游(Publisher)手里有 N 个现成的数，想发多快都行；下游(Subscriber)每秒只处理得了 100 个。
 * 用法：java RsDemo.java 模式 [N]
 *   paced      下游先 request(64)，之后每处理完 1 个再 request(1)
 *   pause      同上，但处理到第 200 个时停 2 秒，这 2 秒里不调用 request
 *   unbounded  下游一上来就 request(Long.MAX_VALUE)，等于不设上限
 * 下面两种在上游和下游之间加一个中间环节：每秒只转 119 个，最多存 20 个(照着第二篇的窄路做)；下游不限速
 *   relay      中间环节也用 request 向上游报余量
 *   relay-drop 中间环节不报余量，存不下就丢
 */
public class RsDemo {
    static final int CAP = 64;                 // 下游愿意同时存多少个(和 recv.py 的 --cap 一样)
    static final int RATE = 100;               // 下游每秒处理多少个
    static final long T0 = System.nanoTime();
    static final AtomicInteger sent = new AtomicInteger(), done = new AtomicInteger(), maxQueue = new AtomicInteger();

    static double now() { return (System.nanoTime() - T0) / 1e9; }

    static synchronized void say(String who, String msg) {
        System.out.printf("%7.3f 秒 [%s] %s%n", now(), who, msg);
    }

    /** 上游：下游要多少给多少，一个也不多给(规范 1.1)。 */
    static class Source implements Publisher<Integer> {
        final int total;
        final Object lock = new Object();
        long demand;                           // 额度：下游已经要了、上游还没给的个数
        boolean cancelled;
        int requests, stalls;                  // request 被调用了几次；额度用完停了几次
        double stalled, stallStart = -1, finishedAt;

        Source(int total) { this.total = total; }

        public void subscribe(Subscriber<? super Integer> sub) {
            sub.onSubscribe(new Subscription() {
                public void request(long n) {
                    if (n <= 0) {              // 规范 3.9
                        sub.onError(new IllegalArgumentException("request 的个数必须大于 0"));
                        return;
                    }
                    synchronized (lock) {
                        long before = demand;
                        demand = demand + n < 0 ? Long.MAX_VALUE : demand + n;    // 规范 3.8：是往上加，不是覆盖
                        if (++requests <= 3)
                            say("上游", "收到 request(" + (n == Long.MAX_VALUE ? "Long.MAX_VALUE" : n) + ")，额度 "
                                    + before + " → " + (demand == Long.MAX_VALUE ? "不设上限" : demand));
                        lock.notifyAll();
                    }
                }
                public void cancel() {
                    synchronized (lock) { cancelled = true; lock.notifyAll(); }
                }
            });
            new Thread(() -> emit(sub), "source").start();
        }

        void emit(Subscriber<? super Integer> sub) {
            try {
                for (int i = 0; i < total; i++) {
                    synchronized (lock) {
                        if (demand == 0) {     // 额度用完：一个也不能发，等下游再要
                            if (++stalls <= 2) say("上游", "已发出 " + i + " 个，额度用完，停下等");
                            stallStart = now();
                            while (demand == 0 && !cancelled) lock.wait();
                            stalled += now() - stallStart;
                            stallStart = -1;
                        }
                        if (cancelled) return;
                        if (demand != Long.MAX_VALUE) demand--;
                    }
                    sub.onNext(i);
                    sent.incrementAndGet();
                }
                finishedAt = now();
                sub.onComplete();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }

        double stalledSoFar() {
            synchronized (lock) { return stalled + (stallStart >= 0 ? now() - stallStart : 0); }
        }
    }

    /** 下游：onNext 里只把东西放进自己的队列就返回；另一个线程按每秒 100 个的速度处理。 */
    static class Sink implements Subscriber<Integer> {
        final String mode;
        final int rate;                        // 每秒处理多少个；0 = 不限速
        final ConcurrentLinkedQueue<Integer> queue = new ConcurrentLinkedQueue<>();
        final AtomicInteger queued = new AtomicInteger();
        final CountDownLatch finished = new CountDownLatch(1);
        volatile boolean complete;
        Subscription sub;

        Sink(String mode) { this.mode = mode; this.rate = mode.startsWith("relay") ? 0 : RATE; }

        public void onSubscribe(Subscription s) {
            sub = s;
            new Thread(this::work, "sink").start();
            s.request(mode.equals("unbounded") ? Long.MAX_VALUE : CAP);
        }

        public void onNext(Integer x) {
            queue.add(x);
            maxQueue.accumulateAndGet(queued.incrementAndGet(), Math::max);
        }

        public void onError(Throwable t) { say("下游", "出错：" + t.getMessage()); }

        public void onComplete() { complete = true; }

        void work() {
            final long step = rate > 0 ? 1_000_000_000L / rate : 0;   // 处理一个占 10 毫秒
            long next = System.nanoTime();
            try {
                while (true) {
                    Integer x = queue.poll();
                    if (x == null) {
                        if (complete) break;
                        Thread.sleep(1);
                        continue;
                    }
                    queued.decrementAndGet();
                    if (System.nanoTime() - next > 50_000_000L) next = System.nanoTime();   // 闲了很久：从现在重新算
                    next += step;
                    long wait = next - System.nanoTime();      // 按时刻对齐：睡过头的部分下一个补回来，平均正好每秒 RATE 个
                    if (rate > 0 && wait > 0) Thread.sleep(wait / 1_000_000, (int) (wait % 1_000_000));
                    int n = done.incrementAndGet();
                    if (mode.equals("pause") && n == 200) {
                        say("下游", "处理完 200 个，停 2 秒，这 2 秒里不调用 request");
                        Thread.sleep(2000);
                        next = System.nanoTime();
                        say("下游", "接着处理");
                    }
                    if (!mode.equals("unbounded")) sub.request(1);   // 处理完一个，再要一个
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            finished.countDown();
        }
    }

    /**
     * 中间环节：照着第二篇的窄路做，每秒只转 119 个，最多存 20 个。
     * participates = true ：它也用 request 向上游报余量。先要 20 个，每转走 1 个再要 1 个。
     * participates = false：它不报余量(一上来就要 Long.MAX_VALUE)，存不下就丢，像一台路由器。
     */
    static class Relay implements Processor<Integer, Integer> {
        static final int ROOM = 20, PER_SECOND = 119;
        final boolean participates;
        final Object lock = new Object();
        final ArrayDeque<Integer> queue = new ArrayDeque<>();
        Subscription up;
        Subscriber<? super Integer> down;
        long downDemand;
        boolean upComplete;
        volatile int dropped, forwarded, longest, stored;

        Relay(boolean participates) { this.participates = participates; }

        // 面向上游，它是下游(Subscriber)
        public void onSubscribe(Subscription s) {
            up = s;
            s.request(participates ? ROOM : Long.MAX_VALUE);
        }

        public void onNext(Integer x) {
            synchronized (lock) {
                if (queue.size() >= ROOM) {        // 存不下：丢。报余量的那种写法走不到这里
                    dropped++;
                    return;
                }
                queue.add(x);
                stored = queue.size();
                longest = Math.max(longest, stored);
                lock.notifyAll();
            }
        }

        public void onError(Throwable t) { say("中间", "出错：" + t.getMessage()); }

        public void onComplete() {
            synchronized (lock) { upComplete = true; lock.notifyAll(); }
        }

        // 面向下游，它是上游(Publisher)
        public void subscribe(Subscriber<? super Integer> sub) {
            down = sub;
            sub.onSubscribe(new Subscription() {
                public void request(long n) {
                    synchronized (lock) {
                        downDemand = downDemand + n < 0 ? Long.MAX_VALUE : downDemand + n;
                        lock.notifyAll();
                    }
                }
                public void cancel() { }
            });
            new Thread(this::forward, "relay").start();
        }

        void forward() {
            final long step = 1_000_000_000L / PER_SECOND;
            long next = System.nanoTime();
            try {
                while (true) {
                    synchronized (lock) {                  // 等到手里有货、下游也还要
                        while (queue.isEmpty() || downDemand == 0) {
                            if (queue.isEmpty() && upComplete) {
                                down.onComplete();
                                return;
                            }
                            lock.wait();
                        }
                    }
                    if (System.nanoTime() - next > 50_000_000L) next = System.nanoTime();
                    next += step;
                    long wait = next - System.nanoTime();  // 每秒只转 PER_SECOND 个
                    if (wait > 0) Thread.sleep(wait / 1_000_000, (int) (wait % 1_000_000));
                    Integer x;
                    synchronized (lock) {                  // 转走的那一刻才把它从存放处拿掉
                        x = queue.poll();
                        stored = queue.size();
                        if (downDemand != Long.MAX_VALUE) downDemand--;
                    }
                    down.onNext(x);
                    forwarded++;
                    if (participates) up.request(1);   // 转走一个，腾出一个位置，再向上游要一个
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        int total = args.length > 1 ? Integer.parseInt(args[1]) : 1000;
        Source source = new Source(total);
        Sink sink = new Sink(mode);
        Relay relay = mode.startsWith("relay") ? new Relay(mode.equals("relay")) : null;
        Thread monitor = new Thread(() -> {                   // 每过 1 秒报一次
            int lastSent = 0, lastDone = 0;
            try {
                for (int k = 1; ; k++) {
                    Thread.sleep(Math.max(0, (long) ((k - now()) * 1000)));
                    int s = sent.get(), d = done.get();
                    if (relay == null)
                        say("每秒", "第 " + k + " 秒：上游发出 " + (s - lastSent) + " 个，下游处理 " + (d - lastDone)
                                + " 个，下游队列里现在 " + sink.queued.get() + " 个");
                    else
                        say("每秒", "第 " + k + " 秒：上游发出 " + (s - lastSent) + " 个；中间现在存着 " + relay.stored
                                + " 个，累计丢掉 " + relay.dropped + " 个；下游收到 " + (d - lastDone) + " 个");
                    lastSent = s;
                    lastDone = d;
                }
            } catch (InterruptedException e) { /* 结束 */ }
        }, "monitor");
        monitor.setDaemon(true);
        monitor.start();
        if (relay == null) {
            source.subscribe(sink);
        } else {                                              // 上游 → 中间环节 → 下游
            relay.subscribe(sink);
            source.subscribe(relay);
        }
        sink.finished.await();
        monitor.interrupt();
        if (relay != null) {
            say("结果", "上游发出 " + sent.get() + " 个，最后一个在第 " + String.format("%.3f", source.finishedAt)
                    + " 秒发出；因为额度用完停了 " + source.stalls + " 次，合计 " + String.format("%.2f", source.stalledSoFar()) + " 秒");
            say("结果", "中间环节转走 " + relay.forwarded + " 个，丢掉 " + relay.dropped + " 个，最多同时存着 " + relay.longest
                    + " 个；下游收到 " + done.get() + " 个，用了 " + String.format("%.2f", now()) + " 秒");
            return;
        }
        say("结果", "上游发出 " + sent.get() + " 个，最后一个在第 " + String.format("%.3f", source.finishedAt) + " 秒发出；"
                + "request 被调用 " + source.requests + " 次");
        say("结果", "上游因为额度用完停了 " + source.stalls + " 次，合计 " + String.format("%.2f", source.stalledSoFar())
                + " 秒；下游队列最长 " + maxQueue.get() + " 个；下游全部处理完用了 " + String.format("%.2f", now()) + " 秒");
    }
}
