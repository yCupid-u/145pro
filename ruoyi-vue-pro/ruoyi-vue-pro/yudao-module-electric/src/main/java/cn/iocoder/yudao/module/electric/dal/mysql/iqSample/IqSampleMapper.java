package cn.iocoder.yudao.module.electric.dal.mysql.iqSample;

import cn.iocoder.yudao.framework.common.pojo.PageResult;
import cn.iocoder.yudao.framework.mybatis.core.query.LambdaQueryWrapperX;
import cn.iocoder.yudao.framework.mybatis.core.mapper.BaseMapperX;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSamplePageReqVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO ;
import org.apache.ibatis.annotations.Mapper;

/**
 * IQ样本 Mapper
 *
 * @author 芋道源码
 */
@Mapper
public interface IqSampleMapper extends BaseMapperX<IqSampleDO> {

    default PageResult<IqSampleDO> selectPage(IqSamplePageReqVO reqVO) {
        return selectPage(reqVO, new LambdaQueryWrapperX<IqSampleDO>()
                .eqIfPresent(IqSampleDO::getPath, reqVO.getPath())
                .likeIfPresent(IqSampleDO::getFileName, reqVO.getFileName())
//                .eqIfPresent(IqSampleDO::getSignalType, reqVO.getSignalType())
                .eqIfPresent(IqSampleDO::getStatus, reqVO.getStatus())
//                .betweenIfPresent(IqSampleDO::getSampleTime, reqVO.getSampleTime())
                .eqIfPresent(IqSampleDO::getSamplesPerCapture, reqVO.getSamplesPerCapture())
                .eqIfPresent(IqSampleDO::getMedium, reqVO.getMedium())
                .eqIfPresent(IqSampleDO::getCenterFrequency, reqVO.getCenterFrequency())
                .eqIfPresent(IqSampleDO::getBandwidth, reqVO.getBandwidth())
                .eqIfPresent(IqSampleDO::getSignalInject, reqVO.getSignalInject())
                .eqIfPresent(IqSampleDO::getReferenceLevel, reqVO.getReferenceLevel())
                // 【修正点】新增采样率和比例因子的查询条件
                .eqIfPresent(IqSampleDO::getSampleRate, reqVO.getSampleRate())
                .eqIfPresent(IqSampleDO::getScaleFactor, reqVO.getScaleFactor())
                .eqIfPresent(IqSampleDO::getSignalType, reqVO.getSignalType())
                .likeIfPresent(IqSampleDO::getSignalSpecialType, reqVO.getSignalSpecialType())
                .betweenIfPresent(IqSampleDO::getCreateTime, reqVO.getCreateTime())
                .orderByDesc(IqSampleDO::getId));
    }

}