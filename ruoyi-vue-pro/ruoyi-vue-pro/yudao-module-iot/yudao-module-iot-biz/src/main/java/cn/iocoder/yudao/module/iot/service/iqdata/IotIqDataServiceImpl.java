// ...existing code...
import java.util.concurrent.TimeUnit;

@Service
@Slf4j
public class IotIqDataServiceImpl implements IotIqDataService {

    // --- 网络配置 ---
    private static final String ZMQ_ADDRESS = "tcp://localhost:5555";
    // --- 存储配置 ---
    private static final String OUTPUT_FILE_NAME = "iq_data_raw.bin";
    // --- 线程间通信队列 ---
    private static final BlockingQueue<Object> dataQueue = new ArrayBlockingQueue<>(100);
    // --- 定义一个特殊的“毒丸”对象，用于通知消费者线程结束 ---
    private static final Object POISON_PILL = new Object();
    // --- 新增: 设置接收多少个数据块后程序自动停止 (用于演示和调试) ---
    private static final int CAPTURES_TO_RECEIVE = 10;


    private final ExecutorService executor = Executors.newFixedThreadPool(2); // 需要两个线程：一个给Python进程，一个给ZMQ接收器

    @Override
    public void startAcquisition() {
        // 启动文件写入线程 (消费者)
        Thread storageThread = new Thread(this::consumeAndWriteToFile, "Storage-Thread");
        storageThread.start();

        // 启动ZMQ接收器 (队列的生产者)
        executor.submit(this::receiveFromZmqAndProduceToQueue);

        // 启动Python脚本 (ZMQ的生产者)
        executor.submit(this::runPythonProducer);
    }

    /**
     * 运行 Python 生产者脚本
     */
    private void runPythonProducer() {
        log.info("准备启动 Python 生产者脚本...");
        try {
            // 注意：这里需要确保 'python' 命令在系统 PATH 中，
            // 或者提供 Python 解释器的绝对路径。
            // 脚本的路径也需要根据实际部署环境进行调整。
            String scriptPath = "src/main/resources/py/iq_Producer_zmq(1).py";
            ProcessBuilder processBuilder = new ProcessBuilder("python", scriptPath);
            processBuilder.redirectErrorStream(true);
            Process process = processBuilder.start();

            // 读取脚本输出
            try (var reader = new java.io.BufferedReader(new java.io.InputStreamReader(process.getInputStream()))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    log.info("[Python Script]: {}", line);
                }
            }

            int exitCode = process.waitFor();
            log.info("Python 脚本执行完毕，退出码: {}", exitCode);

        } catch (IOException | InterruptedException e) {
            log.error("执行 Python 脚本时出错", e);
            Thread.currentThread().interrupt();
        }
        // 注意：Python脚本结束后，ZMQ接收线程会因为超时或接收到指定数量的数据而自然结束，
        // 然后它会发送POISON_PILL来停止文件写入线程。
    }

    /**
     * ZMQ接收逻辑：作为订阅者，接收数据并放入队列。
     */
    private void receiveFromZmqAndProduceToQueue() {
        log.info("初始化 ZeroMQ 订阅者 (队列生产者)...");
        try (ZMQ.Context context = ZMQ.context(1);
             ZMQ.Socket subscriber = context.socket(SocketType.SUB)) {

            // 使用 connect 而不是 bind，因为 Python 生产者是发布者(bind)
            subscriber.connect(ZMQ_ADDRESS);
            subscriber.subscribe("".getBytes(ZMQ.CHARSET));
            log.info("订阅者已连接。等待 {} 个 IQ 数据捕获...", CAPTURES_TO_RECEIVE);

            for (int i = 0; i < CAPTURES_TO_RECEIVE; i++) {
                byte[] receivedBytes = subscriber.recv();
                if (receivedBytes == null) {
                    log.warn("收到 null，生产者可能已停止。正在退出。");
                    break;
                }
                // 注意：这里我们直接将 byte[] 放入队列，让消费线程反序列化
                // 这样可以减少ZMQ线程的负担
                dataQueue.put(receivedBytes);
                log.info("已接收并排队捕获 {}/{}", i + 1, CAPTURES_TO_RECEIVE);
            }

        } catch (ZMQException e) {
            // ETERM 表示上下文被终止，是正常关闭的一部分
            if (e.getErrorCode() != ZMQ.Error.ETERM.getCode()) {
                log.error("ZMQ 订阅者出错", e);
            }
        } catch (InterruptedException e) {
            log.warn("ZMQ 订阅者线程被中断。");
            Thread.currentThread().interrupt();
        } finally {
            try {
                // 接收完所有预期数据后，放入“毒丸”来通知消费者线程停止
                log.info("ZMQ 接收完成。向消费者线程发送停止信号...");
                dataQueue.put(POISON_PILL);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
        log.info("ZMQ 订阅者线程已完成。");
    }


    /**
     * 消费者逻辑：负责从队列中取出数据并写入文件，直到遇到“毒丸”。
     */
    public void consumeAndWriteToFile() {
        log.info("存储线程 (消费者) 已启动。等待队列中的数据...");
        try (BufferedOutputStream outputStream = new BufferedOutputStream(new FileOutputStream(OUTPUT_FILE_NAME))) {
            while (true) { // 无限循环，直到遇到毒丸
                Object item = dataQueue.poll(20, TimeUnit.SECONDS); // 增加超时时间以等待Python启动

                if (item == null) {
                    log.warn("存储线程等待数据超时。可能生产者未能成功启动或发送数据。正在退出。");
                    break;
                }

                if (item == POISON_PILL) {
                    log.info("消费者收到停止信号。正在完成操作。");
                    break; // 退出循环
                }

                // 反序列化现在在消费者线程完成
                byte[] receivedBytes = (byte[]) item;
                float[] iqDataToStore = deserializeIQ(receivedBytes);

                ByteBuffer byteBuffer = ByteBuffer.allocate(iqDataToStore.length * 4);
                byteBuffer.order(ByteOrder.LITTLE_ENDIAN);
                byteBuffer.asFloatBuffer().put(iqDataToStore);
                outputStream.write(byteBuffer.array());
                log.info("已将 {} 个 IQ 样本写入 {}", iqDataToStore.length / 2, OUTPUT_FILE_NAME);
            }
        } catch (IOException e) {
            log.error("存储线程发生 IO 异常", e);
        } catch (InterruptedException e) {
            log.warn("存储线程被中断。正在关闭。");
            Thread.currentThread().interrupt();
        }
        log.info("存储线程已完成。");
    }

    /**
     * 反序列化IQ数据
     * @param receivedBytes 从ZMQ收到的字节数组
     * @return float数组
     */
    private float[] deserializeIQ(byte[] receivedBytes) {
        // 每个IQ对是2个float，每个float是4字节，所以总共8字节
        int numFloats = receivedBytes.length / 4;
        float[] iqData = new float[numFloats];
        ByteBuffer.wrap(receivedBytes)
                .order(ByteOrder.LITTLE_ENDIAN)
                .asFloatBuffer()
                .get(iqData);
        return iqData;
    }
}

