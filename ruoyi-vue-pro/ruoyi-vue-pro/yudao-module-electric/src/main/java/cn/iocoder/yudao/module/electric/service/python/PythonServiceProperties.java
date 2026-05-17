package cn.iocoder.yudao.module.electric.service.python;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Data
@Component
@ConfigurationProperties(prefix = "yudao.python-service")
public class PythonServiceProperties {

    private String socket = "localhost:5000";

    private String url = "http://localhost:5000";

    private int connectTimeoutMillis = 3000;

    private int readTimeoutMillis = 120000;

    private int retryMaxAttempts = 2;

    private long retryBackoffMillis = 300L;

    public String normalizedUrl() {
        if (url == null || url.isBlank()) {
            return "http://localhost:5000";
        }
        return url.endsWith("/") ? url.substring(0, url.length() - 1) : url;
    }
}
