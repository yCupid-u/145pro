package cn.iocoder.yudao.module.denoising.dal.mysql.csvrecords;

import java.util.*;

import cn.iocoder.yudao.framework.common.pojo.PageResult;
import cn.iocoder.yudao.framework.mybatis.core.query.LambdaQueryWrapperX;
import cn.iocoder.yudao.framework.mybatis.core.mapper.BaseMapperX;
import cn.iocoder.yudao.module.denoising.dal.dataobject.csvrecords.CsvRecordsDO;
import org.apache.ibatis.annotations.Mapper;
import cn.iocoder.yudao.module.denoising.controller.admin.csvrecords.vo.*;

/**
 * 包含带噪和纯净信号的CSV文件记录 Mapper
 *
 * @author 芋道源码
 */
@Mapper
public interface CsvRecordsMapper extends BaseMapperX<CsvRecordsDO> {

    default PageResult<CsvRecordsDO> selectPage(CsvRecordsPageReqVO reqVO) {
        return selectPage(reqVO, new LambdaQueryWrapperX<CsvRecordsDO>()
                .likeIfPresent(CsvRecordsDO::getFileName, reqVO.getFileName())
                .eqIfPresent(CsvRecordsDO::getCsvFilePath, reqVO.getCsvFilePath())
                .eqIfPresent(CsvRecordsDO::getSignalType, reqVO.getSignalType())
                .eqIfPresent(CsvRecordsDO::getMedium, reqVO.getMedium())
                .eqIfPresent(CsvRecordsDO::getSampleRate, reqVO.getSampleRate())
                .eqIfPresent(CsvRecordsDO::getSampleLength, reqVO.getSampleLength())
                .eqIfPresent(CsvRecordsDO::getSignalParamValue, reqVO.getSignalParamValue())
                .betweenIfPresent(CsvRecordsDO::getCreateTime, reqVO.getCreateTime())
                .orderByDesc(CsvRecordsDO::getId));
    }

}