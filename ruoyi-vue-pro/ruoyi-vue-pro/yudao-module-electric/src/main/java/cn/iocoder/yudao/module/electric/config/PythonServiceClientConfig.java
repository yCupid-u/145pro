package cn.iocoder.yudao.module.electric.config;

import cn.iocoder.yudao.module.electric.service.python.PythonServiceProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import java.time.Duration;

@Configuration
public class PythonServiceClientConfig {

    @Bean("pythonRestClient")
    public RestClient pythonRestClient(RestClient.Builder builder, PythonServiceProperties properties) {
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(Duration.ofMillis(properties.getConnectTimeoutMillis()));
        requestFactory.setReadTimeout(Duration.ofMillis(properties.getReadTimeoutMillis()));
        return builder
                .baseUrl(properties.normalizedUrl())
                .requestFactory(requestFactory)
                .build();
    }
}
