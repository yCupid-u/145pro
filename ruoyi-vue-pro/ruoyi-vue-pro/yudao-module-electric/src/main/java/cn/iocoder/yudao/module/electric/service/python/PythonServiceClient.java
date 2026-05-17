package cn.iocoder.yudao.module.electric.service.python;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

@Slf4j
@Service
public class PythonServiceClient {

    @Resource
    private PythonServiceProperties properties;

    @Resource
    @Qualifier("pythonRestClient")
    private RestClient restClient;

    @Autowired(required = false)
    private MeterRegistry meterRegistry;

    public <T> T get(String operation, String path, Class<T> responseType) {
        return getEntity(operation, path, responseType).getBody();
    }

    public <T> ResponseEntity<T> getEntity(String operation, String path, Class<T> responseType) {
        return execute(operation, () -> restClient.get()
                .uri(path)
                .retrieve()
                .toEntity(responseType));
    }

    public <T> T post(String operation, String path, Object requestBody, Class<T> responseType) {
        return postEntity(operation, path, requestBody, responseType).getBody();
    }

    public <T> ResponseEntity<T> postEntity(String operation, String path, Object requestBody, Class<T> responseType) {
        return execute(operation, () -> {
            RestClient.RequestBodySpec spec = restClient.post().uri(path);
            RestClient.RequestHeadersSpec<?> headersSpec = requestBody == null ? spec : spec.body(requestBody);
            return headersSpec.retrieve().toEntity(responseType);
        });
    }

    private <T> ResponseEntity<T> execute(String operation, Supplier<ResponseEntity<T>> action) {
        int maxAttempts = Math.max(1, properties.getRetryMaxAttempts());
        Throwable lastFailure = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long startNanos = System.nanoTime();
            try {
                ResponseEntity<T> response = action.get();
                recordMetrics(operation, "success", System.nanoTime() - startNanos);
                return response;
            } catch (RestClientResponseException ex) {
                lastFailure = ex;
                recordMetrics(operation, "http_" + ex.getStatusCode().value(), System.nanoTime() - startNanos);
                if (!isRetryableStatus(ex.getStatusCode().value()) || attempt >= maxAttempts) {
                    throw toException(operation, attempt, ex);
                }
                sleepBeforeRetry(operation, attempt, ex);
            } catch (ResourceAccessException ex) {
                lastFailure = ex;
                recordMetrics(operation, "io_error", System.nanoTime() - startNanos);
                if (attempt >= maxAttempts) {
                    throw toException(operation, attempt, ex);
                }
                sleepBeforeRetry(operation, attempt, ex);
            } catch (RestClientException ex) {
                lastFailure = ex;
                recordMetrics(operation, "client_error", System.nanoTime() - startNanos);
                throw toException(operation, attempt, ex);
            }
        }

        throw toException(operation, maxAttempts, lastFailure);
    }

    private boolean isRetryableStatus(int statusCode) {
        return statusCode == 408 || statusCode == 429 || statusCode >= 500;
    }

    private void sleepBeforeRetry(String operation, int attempt, Throwable failure) {
        long backoffMillis = Math.max(0L, properties.getRetryBackoffMillis());
        log.warn("[python-service][operation={}, attempt={}] failed, retrying in {} ms",
                operation, attempt, backoffMillis, failure);
        if (backoffMillis <= 0L) {
            return;
        }
        try {
            Thread.sleep(backoffMillis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new PythonServiceException("Interrupted while retrying Python service call: " + operation, interrupted);
        }
    }

    private PythonServiceException toException(String operation, int attempts, Throwable failure) {
        String message = "Python service call failed: operation=" + operation + ", attempts=" + attempts;
        return new PythonServiceException(message, failure);
    }

    private void recordMetrics(String operation, String outcome, long durationNanos) {
        if (meterRegistry == null) {
            return;
        }
        Timer.builder("electric.python.client.duration")
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(meterRegistry)
                .record(durationNanos, TimeUnit.NANOSECONDS);
        Counter.builder("electric.python.client.calls")
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(meterRegistry)
                .increment();
    }
}
