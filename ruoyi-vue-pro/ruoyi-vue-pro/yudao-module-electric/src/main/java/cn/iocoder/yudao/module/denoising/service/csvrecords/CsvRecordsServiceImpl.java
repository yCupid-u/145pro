package cn.iocoder.yudao.module.denoising.service.csvrecords;

import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.CsvCaptureTaskCreateReqVO;
import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolCaptureReqVO;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;

import java.time.LocalDateTime;
import java.util.*;
import cn.iocoder.yudao.module.denoising.controller.admin.csvrecords.vo.*;
import cn.iocoder.yudao.module.denoising.dal.dataobject.csvrecords.CsvRecordsDO;
import cn.iocoder.yudao.framework.common.pojo.PageResult;
import cn.iocoder.yudao.framework.common.util.object.BeanUtils;

import cn.iocoder.yudao.module.denoising.dal.mysql.csvrecords.CsvRecordsMapper;

import static cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil.exception;
import static cn.iocoder.yudao.module.denoising.enums.ErrorCodeConstants.*;

/**
 * 包含带噪和纯净信号的CSV文件记录 Service 实现类
 *
 * @author 芋道源码
 */
@Service
@Validated
@Slf4j
public class CsvRecordsServiceImpl implements CsvRecordsService {

    @Resource
    private CsvRecordsMapper csvRecordsMapper;

    @Override
    public Integer createCsvRecords(CsvRecordsSaveReqVO createReqVO) {
        // 插入
        CsvRecordsDO csvRecords = BeanUtils.toBean(createReqVO, CsvRecordsDO.class);
        csvRecordsMapper.insert(csvRecords);
        // 返回
        return csvRecords.getId();
    }

    @Override
    public void updateCsvRecords(CsvRecordsSaveReqVO updateReqVO) {
        // 校验存在
        validateCsvRecordsExists(updateReqVO.getId());
        // 更新
        CsvRecordsDO updateObj = BeanUtils.toBean(updateReqVO, CsvRecordsDO.class);
        csvRecordsMapper.updateById(updateObj);
    }

    @Override
    public void deleteCsvRecords(Integer id) {
        // 校验存在
        validateCsvRecordsExists(id);
        // 删除
        csvRecordsMapper.deleteById(id);
    }

    private void validateCsvRecordsExists(Integer id) {
        if (csvRecordsMapper.selectById(id) == null) {
            throw exception(CSV_RECORDS_NOT_EXISTS);
        }
    }

    @Override
    public CsvRecordsDO getCsvRecords(Integer id) {
        return csvRecordsMapper.selectById(id);
    }

    @Override
    public PageResult<CsvRecordsDO> getCsvRecordsPage(CsvRecordsPageReqVO pageReqVO) {
        return csvRecordsMapper.selectPage(pageReqVO);
    }



    @Override
    public void createCsvRecordFromRigolCapture(RigolCaptureReqVO params, String filePath) {
        log.info("[createCsvRecordFromRigolCapture] 开始为Rigol采集结果创建记录，文件路径: {}", filePath);
        CsvRecordsDO record = new CsvRecordsDO();

        // 从采集参数中复制信息
        record.setFileName(params.getFilename());
        record.setCsvFilePath(filePath);
        record.setSignalType(params.getSignalType());
        record.setMedium(params.getMedium());
        record.setSampleRate(params.getSampleRate());
        record.setSignalParamValue(params.getSignalParamValue());

        // 将 Rigol 的采集深度字符串（如 '100k'）转换为整数
        record.setSampleLength(convertSampleDepthToLength(params.getSampleDepth()));

        record.setProcessedAt(LocalDateTime.now()); // 设置处理时间为当前时间

        csvRecordsMapper.insert(record);
        log.info("[createCsvRecordFromRigolCapture] Rigol采集记录插入数据库成功，ID: {}", record.getId());

    }

    /**
     * 将带有单位（k, m）的采样深度字符串转换为整数。
     * 例如： "100k" -> 100000, "1M" -> 1000000
     *
     * @param sampleDepth 采样深度字符串
     * @return 转换后的整数值
     */
    private Integer convertSampleDepthToLength(String sampleDepth) {
        if (sampleDepth == null || sampleDepth.trim().isEmpty()) {
            return null;
        }
        String lowerCaseSampleDepth = sampleDepth.toLowerCase().trim();
        try {
            if (lowerCaseSampleDepth.endsWith("k")) {
                double value = Double.parseDouble(lowerCaseSampleDepth.substring(0, lowerCaseSampleDepth.length() - 1));
                return (int) (value * 1000);
            } else if (lowerCaseSampleDepth.endsWith("m")) {
                double value = Double.parseDouble(lowerCaseSampleDepth.substring(0, lowerCaseSampleDepth.length() - 1));
                return (int) (value * 1000_000);
            } else {
                // 尝试直接解析为整数
                return Integer.parseInt(sampleDepth.trim());
            }
        } catch (NumberFormatException e) {
            log.error("无法将 sampleDepth '{}' 解析为整数", sampleDepth, e);
            return null; // 或者根据业务需求抛出异常
        }
    }
}