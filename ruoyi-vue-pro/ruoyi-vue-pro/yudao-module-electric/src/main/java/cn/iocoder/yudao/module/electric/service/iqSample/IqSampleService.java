package cn.iocoder.yudao.module.electric.service.iqSample;

import cn.iocoder.yudao.module.electric.controller.admin.capture.vo.CaptureTaskCreateReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSamplePageReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSampleSaveReqVO;
import cn.iocoder.yudao.module.electric.service.python.dto.PythonCaptureStatusRespDTO;
import jakarta.validation.*;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.framework.common.pojo.PageResult;

import java.util.Collection;
import java.util.List;

/**
 * IQ样本 Service 接口
 *
 * @author 芋道源码
 */
public interface IqSampleService {

    Long createIqSample(@Valid IqSampleSaveReqVO createReqVO);

    /**
     * 【新增功能】根据采集任务的切片结果，批量创建IQ样本记录
     *
     * @param params 原始的采集参数
     * @param files Python服务返回的文件元数据列表
     * @param sampleRate 采集的实际采样率
     * @param scaleFactor IQ校正比例因子
     */
    void createIqSamplesFromSlices(CaptureTaskCreateReqVO params, List<PythonCaptureStatusRespDTO.FileMetadata> files, Double sampleRate, Double scaleFactor);

    void updateIqSample(@Valid IqSampleSaveReqVO updateReqVO);

    void deleteIqSample(Long id);

    IqSampleDO getIqSample(Long id);

    PageResult<IqSampleDO> getIqSamplePage(IqSamplePageReqVO pageReqVO);

    List<IqSampleDO> getIqSampleList(Collection<Long> ids);

    List<IqSampleDO> getAllIqSamples();
}
