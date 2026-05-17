package cn.iocoder.yudao.module.electric.controller.admin.iqSample;

import cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo.IqDataVO;
import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.electric.service.iqSample.IqDataService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.annotation.Resource;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.io.IOException;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@Tag(name = "管理后台 - IQ数据可视化")
@RestController
@RequestMapping("/electric/iq-data")
@Validated
public class IqDataController {

    @Resource
    private IqDataService iqDataService;

    @GetMapping("/visualize")
    @Operation(summary = "获取IQ样本数据块用于可视化")
    @Parameter(name = "id", description = "IQ样本编号", required = true)
    @Parameter(name = "offset", description = "文件读取偏移量", required = true)
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:query')")
    public CommonResult<IqDataVO> getIqDataChunk(
            @RequestParam("id") Long id,
            @RequestParam(name = "offset", defaultValue = "0") long offset) throws IOException {
        IqDataVO dataChunk = iqDataService.getIqDataChunk(id, offset);
        return success(dataChunk);
    }
}
