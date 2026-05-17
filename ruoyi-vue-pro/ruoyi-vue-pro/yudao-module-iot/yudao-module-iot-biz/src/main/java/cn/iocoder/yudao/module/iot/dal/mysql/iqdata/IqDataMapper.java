package cn.iocoder.yudao.module.iot.dal.mysql.iqdata;

import cn.iocoder.yudao.framework.mybatis.core.mapper.BaseMapperX;
import cn.iocoder.yudao.framework.mybatis.core.query.LambdaQueryWrapperX;
import cn.iocoder.yudao.module.iot.dal.dataobject.iqdata.IqDataDO;
import org.apache.ibatis.annotations.Mapper;

import java.util.List;

/**
 * IQ数据 Mapper
 *
 * @author yCupid
 */
@Mapper
public interface IqDataMapper extends BaseMapperX<IqDataDO> {

}

