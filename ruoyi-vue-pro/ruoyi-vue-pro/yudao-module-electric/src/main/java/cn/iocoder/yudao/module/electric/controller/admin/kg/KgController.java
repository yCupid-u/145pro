package cn.iocoder.yudao.module.electric.controller.admin.kg;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.electric.service.python.PythonServiceClient;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@Tag(name = "管理后台 - 知识图谱分析")
@RestController
@RequestMapping("/electric/kg")
@Validated
@Slf4j
public class KgController {

    @Resource
    private PythonServiceClient pythonServiceClient;

    @Data
    public static class KgRequestVO {
        @NotEmpty(message = "名称不能为空")
        private String source_name;
    }

    @Data
    public static class KgAnswerDTO {
        private String explain;
    }

    @Data
    public static class SourceListDTO {
        private List<String> sources;
    }

    @GetMapping("/sources")
    @Operation(summary = "获取所有泄漏源列表")
    public CommonResult<List<String>> getLeakageSources() {
        try {
            SourceListDTO response = pythonServiceClient.get("kg.sources", "/kg/sources", SourceListDTO.class);
            return success(response == null ? List.of() : response.getSources());
        } catch (Exception e) {
            log.error("[getLeakageSources][python call failed]", e);
            return CommonResult.error(500, "调用知识图谱服务失败: " + e.getMessage());
        }
    }

    @PostMapping("/file-analyze")
    @Operation(summary = "分析指定信号的泄漏源")
    public CommonResult<String> fileAnalyze(@Valid @RequestBody KgRequestVO reqVO) {
        return callKgApi("kg.fileAnalyze", "/kg/file_KGAnalyze", reqVO);
    }

    @PostMapping("/text-analyze")
    @Operation(summary = "分析文本问题")
    public CommonResult<String> textAnalyze(@Valid @RequestBody KgRequestVO reqVO) {
        return callKgApi("kg.textAnalyze", "/kg/text_KGAnalyze", reqVO);
    }

    private CommonResult<String> callKgApi(String operation, String path, KgRequestVO reqVO) {
        try {
            KgAnswerDTO response = pythonServiceClient.post(operation, path, reqVO, KgAnswerDTO.class);
            if (response != null) {
                return success(response.getExplain());
            }
            return CommonResult.error(500, "知识图谱服务响应为空");
        } catch (Exception e) {
            log.error("[callKgApi][python call failed, operation={}]", operation, e);
            return CommonResult.error(500, "调用知识图谱服务失败: " + e.getMessage());
        }
    }
}
