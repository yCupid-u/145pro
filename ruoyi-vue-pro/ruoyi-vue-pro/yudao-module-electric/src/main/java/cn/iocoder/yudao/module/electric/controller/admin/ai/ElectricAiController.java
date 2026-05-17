package cn.iocoder.yudao.module.electric.controller.admin.ai;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiChatReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiChatRespVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiIndexSamplesReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiIndexTextReqVO;
import cn.iocoder.yudao.module.electric.service.ai.ElectricAiService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@Tag(name = "管理后台 - 电磁 AI RAG 助手")
@RestController
@RequestMapping("/electric/ai")
@Validated
public class ElectricAiController {

    @Resource
    private ElectricAiService electricAiService;

    @PostMapping("/chat")
    @Operation(summary = "电磁业务 RAG 对话")
    public CommonResult<ElectricAiChatRespVO> chat(@Valid @RequestBody ElectricAiChatReqVO reqVO) {
        return success(electricAiService.chat(reqVO));
    }

    @PostMapping("/index/samples")
    @Operation(summary = "将 IQ 样本索引到 Elasticsearch 向量库")
    public CommonResult<Integer> indexSamples(@Valid @RequestBody ElectricAiIndexSamplesReqVO reqVO) {
        return success(electricAiService.indexSamples(reqVO));
    }

    @PostMapping("/index/text")
    @Operation(summary = "写入业务文本知识到 Elasticsearch 向量库")
    public CommonResult<Integer> indexText(@Valid @RequestBody ElectricAiIndexTextReqVO reqVO) {
        return success(electricAiService.indexText(reqVO));
    }
}
