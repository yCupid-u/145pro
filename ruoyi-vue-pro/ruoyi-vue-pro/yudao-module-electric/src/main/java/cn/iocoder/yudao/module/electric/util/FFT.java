package cn.iocoder.yudao.module.electric.util;

/**
 * FFT 算法工具类
 * 从 IQVisualizer.java 迁移
 */
public class FFT {
    public static void fft(float[] r, float[] i) {
        int n = r.length;
        if (n == 0) return;

        // 位反转置换
        for (int j = 1, k = 0; j < n; j++) {
            int bit = n >> 1;
            for (; (k & bit) != 0; bit >>= 1) k ^= bit;
            k ^= bit;
            if (j < k) {
                float tr = r[j];
                r[j] = r[k];
                r[k] = tr;
                float ti = i[j];
                i[j] = i[k];
                i[k] = ti;
            }
        }

        // 蝴蝶操作
        for (int len = 2; len <= n; len <<= 1) {
            int h = len >> 1;
            double angle = -2.0 * Math.PI / len;
            float wr = (float) Math.cos(angle);
            float wi = (float) Math.sin(angle);

            for (int j = 0; j < n; j += len) {
                float ur = 1;
                float ui = 0;
                for (int k = 0; k < h; k++) {
                    int m = j + k;
                    int p = m + h;
                    float tr = r[p] * ur - i[p] * ui;
                    float ti = r[p] * ui + i[p] * ur;
                    r[p] = r[m] - tr;
                    i[p] = i[m] - ti;
                    r[m] += tr;
                    i[m] += ti;
                    float nur = ur * wr - ui * wi;
                    ui = ur * wi + ui * wr;
                    ur = nur;
                }
            }
        }
    }
}
