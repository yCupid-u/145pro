package cn.iocoder.yudao.module.iot.service.iqdata;

import cn.iocoder.yudao.framework.common.pojo.PageResult;
import cn.iocoder.yudao.module.iot.api.iqdata.dto.IqDataDTO;
import cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo.IqDataCreateReqVO;
import cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo.IqDataPageReqVO;
import cn.iocoder.yudao.module.iot.convert.iqdata.IqDataConvert;
import cn.iocoder.yudao.module.iot.dal.dataobject.iqdata.IqDataDO;
import cn.iocoder.yudao.module.iot.dal.mysql.iqdata.IqDataMapper;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

import javax.annotation.Resource;

import static cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil.exception;
import static cn.iocoder.yudao.module.iot.enums.ErrorCodeConstants.IQ_DATA_NOT_EXISTS;

/**
 * IQ数据 Service 实现类
 *
 * @author yCupid
 */
@Service
@Validated
public class IqDataServiceImpl implements IqDataService {

    @Resource
    private IqDataMapper iqDataMapper;

    @Override
    public Long createIqData(IqDataCreateReqVO createReqVO) {
        IqDataDO iqData = IqDataConvert.INSTANCE.convert(createReqVO);
        iqDataMapper.insert(iqData);
        return iqData.getId();
    }

    @Override
    public void deleteIqData(Long id) {
        // 校验存在
        validateIqDataExists(id);
        // 删除
        iqDataMapper.deleteById(id);
    }

    private void validateIqDataExists(Long id) {
        if (iqDataMapper.selectById(id) == null) {
            throw exception(IQ_DATA_NOT_EXISTS);
        }
    }

    @Override
    public IqDataDTO getIqData(Long id) {
        IqDataDO iqData = iqDataMapper.selectById(id);
        return IqDataConvert.INSTANCE.convert(iqData);
    }

    @Override
    public PageResult<IqDataDTO> getIqDataPage(IqDataPageReqVO pageReqVO) {
        return IqDataConvert.INSTANCE.convertPage(iqDataMapper.selectPage(pageReqVO, new LambdaQueryWrapperX<IqDataDO>()
                .likeIfPresent(IqDataDO::getFileName, pageReqVO.getFileName())
                .betweenIfPresent(IqDataDO::getCreateTime, pageReqVO.getCreateTime())));
    }

}

