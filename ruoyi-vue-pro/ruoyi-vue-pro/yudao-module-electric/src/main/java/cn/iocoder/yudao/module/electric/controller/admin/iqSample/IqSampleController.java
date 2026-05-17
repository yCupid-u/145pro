package cn.iocoder.yudao.module.electric.controller.admin.iqSample;

import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSamplePageReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSampleRespVO;
import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqSampleSaveReqVO;
import org.springframework.web.bind.annotation.*;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.security.access.prepost.PreAuthorize;
import io.swagger.v3.oas.annotations.tags.Tag;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.Operation;

import jakarta.validation.*;
import jakarta.servlet.http.*;
import java.util.*;
import java.io.IOException;

import cn.iocoder.yudao.framework.common.pojo.PageParam;
import cn.iocoder.yudao.framework.common.pojo.PageResult;
import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.framework.common.util.object.BeanUtils;
import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

import cn.iocoder.yudao.framework.excel.core.util.ExcelUtils;

import cn.iocoder.yudao.framework.apilog.core.annotation.ApiAccessLog;
import static cn.iocoder.yudao.framework.apilog.core.enums.OperateTypeEnum.*;

import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.*;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.module.electric.service.iqSample.IqSampleService;

@Tag(name = "管理后台 - IQ样本")
@RestController
@RequestMapping("/electric/iq-sample")
@Validated
public class IqSampleController {

    @Resource
    private IqSampleService iqSampleService;

    @PostMapping("/create")
    @Operation(summary = "创建IQ样本")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:create')")
    public CommonResult<Long> createIqSample(@Valid @RequestBody IqSampleSaveReqVO createReqVO) {
        return success(iqSampleService.createIqSample(createReqVO));
    }

    @PutMapping("/update")
    @Operation(summary = "更新IQ样本")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:update')")
    public CommonResult<Boolean> updateIqSample(@Valid @RequestBody IqSampleSaveReqVO updateReqVO) {
        iqSampleService.updateIqSample(updateReqVO);
        return success(true);
    }

    @DeleteMapping("/delete")
    @Operation(summary = "删除IQ样本")
    @Parameter(name = "id", description = "编号", required = true)
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:delete')")
    public CommonResult<Boolean> deleteIqSample(@RequestParam("id") Long id) {
        iqSampleService.deleteIqSample(id);
        return success(true);
    }

    @GetMapping("/get")
    @Operation(summary = "获得IQ样本")
    @Parameter(name = "id", description = "编号", required = true, example = "1024")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:query')")
    public CommonResult<IqSampleRespVO> getIqSample(@RequestParam("id") Long id) {
        IqSampleDO iqSample = iqSampleService.getIqSample(id);
        return success(BeanUtils.toBean(iqSample, IqSampleRespVO.class));
    }

    @GetMapping("/page")
    @Operation(summary = "获得IQ样本分页")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:query')")
    public CommonResult<PageResult<IqSampleRespVO>> getIqSamplePage(@Valid IqSamplePageReqVO pageReqVO) {
        PageResult<IqSampleDO> pageResult = iqSampleService.getIqSamplePage(pageReqVO);
        return success(BeanUtils.toBean(pageResult, IqSampleRespVO.class));
    }

    @GetMapping("/export-excel")
    @Operation(summary = "导出IQ样本 Excel")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:export')")
    @ApiAccessLog(operateType = EXPORT)
    public void exportIqSampleExcel(@Valid IqSamplePageReqVO pageReqVO,
              HttpServletResponse response) throws IOException {
        pageReqVO.setPageSize(PageParam.PAGE_SIZE_NONE);
        List<IqSampleDO> list = iqSampleService.getIqSamplePage(pageReqVO).getList();
        // 导出 Excel
        ExcelUtils.write(response, "IQ样本.xls", "数据", IqSampleRespVO.class,
                        BeanUtils.toBean(list, IqSampleRespVO.class));
    }

}