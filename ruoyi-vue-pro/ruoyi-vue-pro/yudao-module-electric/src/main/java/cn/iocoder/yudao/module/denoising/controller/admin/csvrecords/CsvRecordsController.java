package cn.iocoder.yudao.module.denoising.controller.admin.csvrecords;

import org.springframework.web.bind.annotation.*;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.security.access.prepost.PreAuthorize;
import io.swagger.v3.oas.annotations.tags.Tag;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.Operation;

import jakarta.validation.constraints.*;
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

import cn.iocoder.yudao.module.denoising.controller.admin.csvrecords.vo.*;
import cn.iocoder.yudao.module.denoising.dal.dataobject.csvrecords.CsvRecordsDO;
import cn.iocoder.yudao.module.denoising.service.csvrecords.CsvRecordsService;

import lombok.extern.slf4j.Slf4j;

@Tag(name = "管理后台 - 包含带噪和纯净信号的CSV文件记录")
@RestController
@RequestMapping("/denoising/csv-records")
@Validated
@Slf4j
public class CsvRecordsController {

    @Resource
    private CsvRecordsService csvRecordsService;

    @PostMapping("/create")
    @Operation(summary = "创建包含带噪和纯净信号的CSV文件记录")
    @PreAuthorize("@ss.hasPermission('denoising:csv-records:create')")
    public CommonResult<Integer> createCsvRecords(@Valid @RequestBody CsvRecordsSaveReqVO createReqVO) {
        return success(csvRecordsService.createCsvRecords(createReqVO));
    }

    @PutMapping("/update")
    @Operation(summary = "更新包含带噪和纯净信号的CSV文件记录")
    @PreAuthorize("@ss.hasPermission('denoising:csv-records:update')")
    public CommonResult<Boolean> updateCsvRecords(@Valid @RequestBody CsvRecordsSaveReqVO updateReqVO) {
        csvRecordsService.updateCsvRecords(updateReqVO);
        return success(true);
    }

    @DeleteMapping("/delete")
    @Operation(summary = "删除包含带噪和纯净信号的CSV文件记录")
    @Parameter(name = "id", description = "编号", required = true)
    @PreAuthorize("@ss.hasPermission('denoising:csv-records:delete')")
    public CommonResult<Boolean> deleteCsvRecords(@RequestParam("id") Integer id) {
        csvRecordsService.deleteCsvRecords(id);
        return success(true);
    }

    @GetMapping("/get")
    @Operation(summary = "获得包含带噪和纯净信号的CSV文件记录")
    @Parameter(name = "id", description = "编号", required = true, example = "1024")
    @PreAuthorize("@ss.hasPermission('denoising:csv-records:query')")
    public CommonResult<CsvRecordsRespVO> getCsvRecords(@RequestParam("id") Integer id) {
        CsvRecordsDO csvRecords = csvRecordsService.getCsvRecords(id);
        return success(BeanUtils.toBean(csvRecords, CsvRecordsRespVO.class));
    }

    @GetMapping("/page")
    @Operation(summary = "获得包含带噪和纯净信号的CSV文件记录分页")
    @PreAuthorize("@ss.hasPermission('denoising:csv-records:query')")
    public CommonResult<PageResult<CsvRecordsRespVO>> getCsvRecordsPage(@Valid CsvRecordsPageReqVO pageReqVO) {
        log.info("[getCsvRecordsPage][pageReqVO: {}]", pageReqVO);
        PageResult<CsvRecordsDO> pageResult = csvRecordsService.getCsvRecordsPage(pageReqVO);
        return success(BeanUtils.toBean(pageResult, CsvRecordsRespVO.class));
    }

    @GetMapping("/export-excel")
    @Operation(summary = "导出包含带噪和纯净信号的CSV文件记录 Excel")
    @PreAuthorize("@ss.hasPermission('denoising:csv-records:export')")
    @ApiAccessLog(operateType = EXPORT)
    public void exportCsvRecordsExcel(@Valid CsvRecordsPageReqVO pageReqVO,
              HttpServletResponse response) throws IOException {
        pageReqVO.setPageSize(PageParam.PAGE_SIZE_NONE);
        List<CsvRecordsDO> list = csvRecordsService.getCsvRecordsPage(pageReqVO).getList();
        // 导出 Excel
        ExcelUtils.write(response, "包含带噪和纯净信号的CSV文件记录.xls", "数据", CsvRecordsRespVO.class,
                        BeanUtils.toBean(list, CsvRecordsRespVO.class));
    }

}