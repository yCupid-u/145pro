package cn.iocoder.yudao.module.electric.service.iqSample;

import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqDataVO;

import java.io.IOException;

/**
 * IQ 数据可视化服务接口
 *
 * @author Gemini
 */
public interface IqDataService {

    /**
     * 获取并处理一个IQ数据块
     *
     * @param id IQ样本的ID
     * @param offset 文件读取的起始偏移量
     * @return 包含时域和频域数据的VO
     * @throws IOException 文件读取异常
     */
    IqDataVO getIqDataChunk(Long id, long offset) throws IOException;

}
