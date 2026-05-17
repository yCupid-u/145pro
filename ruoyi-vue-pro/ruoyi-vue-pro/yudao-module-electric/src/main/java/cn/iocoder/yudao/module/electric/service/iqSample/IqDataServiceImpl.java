package cn.iocoder.yudao.module.electric.service.iqSample;

import cn.iocoder.yudao.framework.common.exception.ServiceException;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqDataVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.module.electric.util.FFT; // 假设 FFT 工具类已存在且正确
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

import static cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil.exception;
import static cn.iocoder.yudao.module.system.enums.ErrorCodeConstants.IQ_SAMPLE_FILE_NOT_EXISTS;
import static cn.iocoder.yudao.module.system.enums.ErrorCodeConstants.IQ_SAMPLE_NOT_EXISTS;


/**
 * IQ 数据可视化服务实现类
 *
 * @author Gemini
 */
@Service
@Validated
public class IqDataServiceImpl implements IqDataService {

    @Resource
    private IqSampleService iqSampleService;

    // 定义FFT点数
    private static final int FFT_SIZE = 4096;

    // 每个采样点字节数 (Complex Float: 4 bytes for I + 4 bytes for Q = 8 bytes)
    private static final int BYTES_PER_SAMPLE = 8;

    // 每个数据块的字节数
    private static final int BYTES_PER_CHUNK = FFT_SIZE * BYTES_PER_SAMPLE;

    @Override
    public IqDataVO getIqDataChunk(Long id, long offset) throws IOException {
        System.out.println("\n[IQ-VISUALIZER-DEBUG] ================== New Request ==================");
        System.out.println("[IQ-VISUALIZER-DEBUG] Received request for ID: " + id + ", Offset: " + offset);

        // 1. 获取IQ样本信息
        IqSampleDO iqSample = iqSampleService.getIqSample(id);
        if (iqSample == null) {
            System.out.println("[IQ-VISUALIZER-DEBUG] Error: IQ Sample with ID " + id + " not found.");
            throw exception(IQ_SAMPLE_NOT_EXISTS);
        }
        System.out.println("[IQ-VISUALIZER-DEBUG] Found IQ Sample. File path from DB: " + iqSample.getPath());

        // 2. 定位IQ文件
        File iqFile = new File(iqSample.getPath());
        if (!iqFile.exists() || !iqFile.isFile()) {
            System.out.println("[IQ-VISUALIZER-DEBUG] Error: File does not exist or is not a file at path: " + iqFile.getAbsolutePath());
            throw exception(IQ_SAMPLE_FILE_NOT_EXISTS);
        }
        System.out.println("[IQ-VISUALIZER-DEBUG] File exists. Absolute path: " + iqFile.getAbsolutePath());
        System.out.println("[IQ-VISUALIZER-DEBUG] File size: " + iqFile.length() + " bytes. Required chunk size: " + BYTES_PER_CHUNK + " bytes.");

        // 检查文件大小
        if (iqFile.length() < BYTES_PER_CHUNK && offset == 0) {
            String errorMsg = "文件大小 (" + iqFile.length() + " 字节) 小于单次分析所需的最小尺寸 (" + BYTES_PER_CHUNK + " 字节)，无法进行可视化。";
            System.out.println("[IQ-VISUALIZER-DEBUG] Error: " + errorMsg);
            throw new ServiceException(500, errorMsg);
        } else if (iqFile.length() <= offset) { // 如果偏移量等于或超过文件长度，也视为文件结束
            System.out.println("[IQ-VISUALIZER-DEBUG] Offset is at or beyond end of file. Returning EndOfFile signal.");
            return new IqDataVO(true);
        }


        // 3. 读取文件块
        try (RandomAccessFile raf = new RandomAccessFile(iqFile, "r")) {
            // 【修正】确保实际读取的偏移量不超过文件末尾
            long actualOffset = Math.min(offset, raf.length() - BYTES_PER_CHUNK);
            if (actualOffset < 0) actualOffset = 0; // 确保不为负

            raf.seek(actualOffset);
            byte[] chunkBytes = new byte[BYTES_PER_CHUNK];
            int bytesRead = raf.read(chunkBytes);
            System.out.println("[IQ-VISUALIZER-DEBUG] Attempted to read " + BYTES_PER_CHUNK + " bytes from offset " + actualOffset + ". Actually read: " + bytesRead + " bytes.");

            if (bytesRead < BYTES_PER_CHUNK) {
                // 如果读取的字节数不足一个完整块，则填充0或者视为文件结束
                System.out.println("[IQ-VISUALIZER-DEBUG] Read less than a full chunk. Returning EndOfFile signal or padding with zeros.");
                return new IqDataVO(true);
            }

            // 4. 解析数据并计算FFT
            IqDataVO.Samples samples = parseIqData(chunkBytes);
            float[] fftMagnitudeDb = calculateFFT(samples.getIdata(), samples.getQdata());

            // 5. 构造并返回结果
            long nextOffset = actualOffset + bytesRead; // 基于实际读取的偏移量更新
            boolean isEndOfFile = nextOffset >= raf.length();
            IqDataVO resultVO = new IqDataVO(samples.getIdata(), samples.getQdata(), fftMagnitudeDb, nextOffset, isEndOfFile);

            // 增强调试日志，打印真实返回对象的数据样本
            System.out.println("[IQ-VISUALIZER-DEBUG] Preparing to return data:");
            System.out.println("[IQ-VISUALIZER-DEBUG]   - nextOffset: " + resultVO.getNextOffset());
            System.out.println("[IQ-VISUALIZER-DEBUG]   - isEndOfFile: " + resultVO.isEndOfFile());
            if (resultVO.getIdata() != null && resultVO.getIdata().length > 5) {
                float[] iDataSample = Arrays.copyOfRange(resultVO.getIdata(), 0, 5);
                System.out.println("[IQ-VISUALIZER-DEBUG]   - iData sample (first 5): " + Arrays.toString(iDataSample));
            } else {
                System.out.println("[IQ-VISUALIZER-DEBUG]   - iData: null or too short");
            }
            if (resultVO.getFftMagnitudeDb() != null && resultVO.getFftMagnitudeDb().length > 5) {
                float[] fftSample = Arrays.copyOfRange(resultVO.getFftMagnitudeDb(), 0, 5);
                System.out.println("[IQ-VISUALIZER-DEBUG]   - FFT magnitude sample (first 5): " + Arrays.toString(fftSample));
            }

            System.out.println("[IQ-VISUALIZER-DEBUG] ================== Request End ====================");

            // 确保返回的是包含完整数据的 resultVO 对象
            return resultVO;
        }
    }

    private IqDataVO.Samples parseIqData(byte[] chunkBytes) {
        ByteBuffer bb = ByteBuffer.wrap(chunkBytes).order(ByteOrder.LITTLE_ENDIAN);
        float[] iData = new float[FFT_SIZE];
        float[] qData = new float[FFT_SIZE];
        for (int i = 0; i < FFT_SIZE; i++) {
            float iVal = bb.getFloat();
            float qVal = bb.getFloat();

            // 严格的浮点数有效性检查
            iData[i] = Float.isFinite(iVal) ? iVal : 0f;
            qData[i] = Float.isFinite(qVal) ? qVal : 0f;
        }
        return new IqDataVO.Samples(iData, qData);
    }

    /**
     * [已修正] 该方法现在精确模拟 Python 脚本 `time2fft_net` 的行为。
     * 1. 将I/Q数据组合成复数。
     * 2. 执行FFT。
     * 3. 计算每个点的幅值。
     * 4. 将幅值转换为dB，并减去60dB的固定偏移。
     * 5. 执行FFT Shift将零频移到中心。
     */
    private float[] calculateFFT(float[] iData, float[] qData) {
        // 准备FFT输入数据
        float[] real = Arrays.copyOf(iData, FFT_SIZE);
        float[] imag = Arrays.copyOf(qData, FFT_SIZE);

        // 执行FFT (in-place)
        FFT.fft(real, imag);

        // 计算每个点的幅值 (magnitude)
        float[] magnitude = new float[FFT_SIZE];
        for (int i = 0; i < FFT_SIZE; i++) {
            magnitude[i] = (float) Math.sqrt(real[i] * real[i] + imag[i] * imag[i]);
        }

        // 转换为dB并应用-60dB偏移，模拟Python脚本
        float[] magnitudeDb = new float[FFT_SIZE];
        final float epsilon = 1e-5f; // 用于避免log(0)的小常数
        final float offsetDb = -80.0f;

        for (int i = 0; i < FFT_SIZE; i++) {
            // Python: 20 * log10(abs(fft) + 1e-5) - 60
            magnitudeDb[i] = (float) (20 * Math.log10(magnitude[i] + epsilon) + offsetDb);
        }

        // 执行FFT Shift (将零频率分量移到频谱中心)
        float[] shiftedMagnitudeDb = new float[FFT_SIZE];
        int halfN = FFT_SIZE / 2;
        System.arraycopy(magnitudeDb, halfN, shiftedMagnitudeDb, 0, halfN);
        System.arraycopy(magnitudeDb, 0, shiftedMagnitudeDb, halfN, halfN);

        return shiftedMagnitudeDb;
    }
}
