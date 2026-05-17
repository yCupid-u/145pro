package cn.iocoder.yudao.module.iot.service.iqdata;

import cn.iocoder.yudao.module.iot.api.iqdata.dto.IqDataDTO;
import cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo.IqDataCreateReqVO;
import cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo.IqDataPageReqVO;
import cn.iocoder.yudao.framework.common.pojo.PageResult;

import javax.validation.Valid;

/**
 * IQ数据 Service 接口
 *
 * @author yCupid
 */
public interface IqDataService {

    /**
     * 创建IQ数据
     *
     * @param createReqVO 创建信息
     * @return 编号
     */
    Long createIqData(@Valid IqDataCreateReqVO createReqVO);

    /**
     * 删除IQ数据
     *
     * @param id 编号
     */
    void deleteIqData(Long id);

    /**
     * 获得IQ数据
     *
     * @param id 编号
     * @return IQ数据
     */
    IqDataDTO getIqData(Long id);

    /**
     * 获得IQ数据分页
     *
     * @param pageReqVO 分页查询
     * @return IQ数据分页
     */
    PageResult<IqDataDTO> getIqDataPage(IqDataPageReqVO pageReqVO);

}

