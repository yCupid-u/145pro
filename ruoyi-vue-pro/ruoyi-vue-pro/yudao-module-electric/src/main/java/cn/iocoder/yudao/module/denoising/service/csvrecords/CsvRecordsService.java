package cn.iocoder.yudao.module.denoising.service.csvrecords;

import java.util.*;

import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.CsvCaptureTaskCreateReqVO;
import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolCaptureReqVO;
import jakarta.validation.*;
import cn.iocoder.yudao.module.denoising.controller.admin.csvrecords.vo.*;
import cn.iocoder.yudao.module.denoising.dal.dataobject.csvrecords.CsvRecordsDO;
import cn.iocoder.yudao.framework.common.pojo.PageResult;

/**
 * 包含带噪和纯净信号的CSV文件记录 Service 接口
 *
 * @author 芋道源码
 */
public interface CsvRecordsService {

    /**
     * 创建包含带噪和纯净信号的CSV文件记录
     *
     * @param createReqVO 创建信息
     * @return 编号
     */
    Integer createCsvRecords(@Valid CsvRecordsSaveReqVO createReqVO);

    /**
     * 更新包含带噪和纯净信号的CSV文件记录
     *
     * @param updateReqVO 更新信息
     */
    void updateCsvRecords(@Valid CsvRecordsSaveReqVO updateReqVO);

    /**
     * 删除包含带噪和纯净信号的CSV文件记录
     *
     * @param id 编号
     */
    void deleteCsvRecords(Integer id);

    /**
     * 获得包含带噪和纯净信号的CSV文件记录
     *
     * @param id 编号
     * @return 包含带噪和纯净信号的CSV文件记录
     */
    CsvRecordsDO getCsvRecords(Integer id);

    /**
     * 获得包含带噪和纯净信号的CSV文件记录分页
     *
     * @param pageReqVO 分页查询
     * @return 包含带噪和纯净信号的CSV文件记录分页
     */
    PageResult<CsvRecordsDO> getCsvRecordsPage(CsvRecordsPageReqVO pageReqVO);

    /**
     * 根据采集任务的结果，创建CSV文件记录
     *
     * @param params 原始的采集参数
     * @param files  Python服务返回的文件元数据列表
     */

    
    /**
     * 【新增方法】从 Rigol 同步采集中创建CSV文件记录
     *
     * @param params 原始采集参数
     * @param filePath Python服务返回的文件路径
     */
    void createCsvRecordFromRigolCapture(RigolCaptureReqVO params, String filePath);

}
