package cn.iocoder.yudao.module.electric.controller.admin.classification;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.Layer2BatchRequestDTO;
import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.Layer2ResultVO;
import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.TwoLayerClassificationResultVO;
import cn.iocoder.yudao.module.electric.service.classification.AnalysisTaskManager;
import cn.iocoder.yudao.module.electric.service.classification.ClassificationService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.error;
import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@Tag(name = "管理后台 - IQ样本智能分类")
@RestController
@RequestMapping("/electric/classification")
public class ClassificationController {

    @Resource
    private ClassificationService classificationService;

    @Resource
    private AnalysisTaskManager taskManager;

    @PostMapping("/classify-layer1")
    @Operation(summary = "对IQ样本进行第一层分类（线缆类型）")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:classify')")
    public CommonResult<TwoLayerClassificationResultVO> classifyLayer1(@RequestBody List<Long> ids) {
        if (ids == null || ids.isEmpty()) {
            return error(400, "请至少选择一个样本进行处理");
        }
        return success(classificationService.performLayer1Classification(ids));
    }

    @PostMapping("/classify-baud-rate")
    @Operation(summary = "对串行线样本进行第二层分类（波特率）")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:classify')")
    public CommonResult<Layer2ResultVO> classifyBaudRate(@RequestBody @Valid Layer2BatchRequestDTO reqDTO) {
        // 【核心修改】: 传递整个 signalSpecialTypes 列表
        return success(classificationService.performBaudRateClassification(reqDTO.getIds(), reqDTO.getSignalSpecialTypes()));
    }

    @PostMapping("/classify-network-protocol")
    @Operation(summary = "对网线样本进行第二层分类（协议）")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:classify')")
    public CommonResult<Layer2ResultVO> classifyNetworkProtocol(@RequestBody @Valid Layer2BatchRequestDTO reqDTO) {
        // 【核心修改】: 传递整个 signalSpecialTypes 列表
        return success(classificationService.performNetworkProtocolClassification(reqDTO.getIds(), reqDTO.getSignalSpecialTypes()));
    }

    @PostMapping("/classify-vga")
    @Operation(summary = "对VGA样本进行第二层分类")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:classify')")
    public CommonResult<Layer2ResultVO> classifyVga(@RequestBody @Valid Layer2BatchRequestDTO reqDTO) {
        // 【核心修改】: 传递整个 signalSpecialTypes 列表
        return success(classificationService.performVgaClassification(reqDTO.getIds(), reqDTO.getSignalSpecialTypes()));
    }

    @PostMapping("/classify-twisted-pair")
    @Operation(summary = "对被复线样本进行第二层分类")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:classify')")
    public CommonResult<Layer2ResultVO> classifyTwistedPair(@RequestBody @Valid Layer2BatchRequestDTO reqDTO) {
        // 【核心修改】: 传递整个 signalSpecialTypes 列表
        return success(classificationService.performTwistedPairClassification(reqDTO.getIds(), reqDTO.getSignalSpecialTypes()));
    }

    @GetMapping("/progress/{taskId}")
    @Operation(summary = "查询分析任务进度")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:classify')")
    public CommonResult<AnalysisTaskManager.TaskStatus> getProgress(@PathVariable String taskId) {
        AnalysisTaskManager.TaskStatus task = taskManager.getTask(taskId);
        if (task == null) {
            return error(404, "任务不存在");
        }
        return success(task);
    }

    @GetMapping("/results/{taskId}")
    @Operation(summary = "获取分析任务结果")
    @PreAuthorize("@ss.hasPermission('electric:iq-sample:classify')")
    public CommonResult<TwoLayerClassificationResultVO> getResults(@PathVariable String taskId) {
        AnalysisTaskManager.TaskStatus task = taskManager.getTask(taskId);
        if (task == null) {
            return error(404, "任务不存在");
        }

        if (!"completed".equals(task.getStatus())) {
            if ("error".equals(task.getStatus())) {
                return error(400, "任务失败: " + task.getMessage());
            } else {
                return error(400, "任务尚未完成");
            }
        }

        return success(task.getResults());
    }
}
