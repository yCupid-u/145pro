package cn.iocoder.yudao.module.iot.convert.iqdata;

import cn.iocoder.yudao.framework.common.pojo.PageResult;
import cn.iocoder.yudao.module.iot.api.iqdata.dto.IqDataDTO;
import cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo.IqDataCreateReqVO;
import cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo.IqDataRespVO;
import cn.iocoder.yudao.module.iot.dal.dataobject.iqdata.IqDataDO;
import org.mapstruct.Mapper;
import org.mapstruct.factory.Mappers;

/**
 * IQ数据 Convert
 *
 * @author yCupid
 */
@Mapper
public interface IqDataConvert {

    IqDataConvert INSTANCE = Mappers.getMapper(IqDataConvert.class);

    IqDataDO convert(IqDataCreateReqVO bean);

    IqDataRespVO convert(IqDataDO bean);

    IqDataDTO convert(IqDataDO bean, boolean ignored);

    PageResult<IqDataRespVO> convertPage(PageResult<IqDataDTO> page);

}

