package cn.iocoder.yudao.module.electric.service.iqSample;

import cn.iocoder.yudao.module.electric.controller.admin.capture.vo.CaptureTaskCreateReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSamplePageReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSampleSaveReqVO;
import cn.iocoder.yudao.module.electric.service.python.dto.PythonCaptureStatusRespDTO;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;

import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.framework.common.pojo.PageResult;
import cn.iocoder.yudao.framework.common.util.object.BeanUtils;

import cn.iocoder.yudao.module.electric.dal.mysql.iqSample.IqSampleMapper;

import java.nio.file.Paths;
import java.util.Collection;
import java.util.List;

import static cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil.exception;
import static cn.iocoder.yudao.module.system.enums.ErrorCodeConstants.*;

/**
 * IQ样本 Service 实现类
 *
 * @author 芋道源码
 */
@Service
@Validated
@Slf4j
public class IqSampleServiceImpl implements IqSampleService {

    @Resource
    private IqSampleMapper iqSampleMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Override
    public Long createIqSample(IqSampleSaveReqVO createReqVO) {
        IqSampleDO iqSample = BeanUtils.toBean(createReqVO, IqSampleDO.class);
        iqSampleMapper.insert(iqSample);
        return iqSample.getId();
    }

    @Override
    public void createIqSamplesFromSlices(CaptureTaskCreateReqVO params, List<PythonCaptureStatusRespDTO.FileMetadata> files, Double sampleRate, Double scaleFactor) {
        log.info("[createIqSamplesFromSlices] 开始批量插入 {} 条IQ样本记录", files.size());

        for (int i = 0; i < files.size(); i++) {
            PythonCaptureStatusRespDTO.FileMetadata file = files.get(i);
            IqSampleDO iqSample = new IqSampleDO();

            // 从原始采集参数中复制通用信息
            iqSample.setCenterFrequency(params.getCenterFreq());
            iqSample.setBandwidth(params.getBandwidth());
            iqSample.setReferenceLevel(params.getReferenceLevel());
            iqSample.setMedium(params.getMedium());
            iqSample.setSignalType(params.getSignalType());
            iqSample.setSignalSpecialType(params.getSignalSpecialType());
            iqSample.setSignalInject(params.getSignalInject());

            // 从Python返回的动态/每个文件的信息
            iqSample.setPath(file.getFilePath());
            iqSample.setFileSize(file.getFileSize());

            // 为每个切片生成一个唯一的文件名, e.g., "capture_test_slice_0000"
            String originalFilename = params.getFilename();
            String sliceFilename = String.format("%s_slice_%04d", originalFilename, i);
            iqSample.setFileName(sliceFilename);

            iqSample.setSamplesPerCapture(file.getSampleCount()); // 每个切片的样本数
            iqSample.setSampleRate(sampleRate);
            iqSample.setScaleFactor(scaleFactor);
            iqSample.setStatus(0); // 默认状态: 未处理

            iqSampleMapper.insert(iqSample);
        }
        log.info("[createIqSamplesFromSlices] 批量插入完成。");
    }


    @Override
    public void updateIqSample(IqSampleSaveReqVO updateReqVO) {
        validateIqSampleExists(updateReqVO.getId());
        IqSampleDO updateObj = BeanUtils.toBean(updateReqVO, IqSampleDO.class);
        iqSampleMapper.updateById(updateObj);
    }

    @Override
    public void deleteIqSample(Long id) {
        validateIqSampleExists(id);
        iqSampleMapper.deleteById(id);
    }

    private void validateIqSampleExists(Long id) {
        if (iqSampleMapper.selectById(id) == null) {
            throw exception(IQ_SAMPLE_NOT_EXISTS);
        }
    }

    @Override
    public IqSampleDO getIqSample(Long id) {
        return iqSampleMapper.selectById(id);
    }

    @Override
    public PageResult<IqSampleDO> getIqSamplePage(IqSamplePageReqVO pageReqVO) {
        return iqSampleMapper.selectPage(pageReqVO);
    }

    @Override
    public List<IqSampleDO> getIqSampleList(Collection<Long> ids) {
        return iqSampleMapper.selectBatchIds(ids);
    }

    @Override
    public List<IqSampleDO> getAllIqSamples() {
        return iqSampleMapper.selectList();
    }
}
