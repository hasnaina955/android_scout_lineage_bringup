// SPDX-License-Identifier: Apache-2.0
// Replay sorted type-37 rows: seconds rx ry rz vx vy vz discontinuity.
#include "DapPrediction.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <numeric>
#include <vector>

struct Sample {
    double time;
    Eigen::Quaternionf pose;
    Eigen::Vector3f velocity;
    float reference;
};

int main() {
    using android::dap::predict;
    const auto q = Eigen::Quaternionf::Identity();
    const Eigen::Vector3f v(0, 0, 1);
    assert(predict(q, v, 0).isApprox(q));
    assert(predict(q, v * 0.1f, 60).isApprox(q));
    assert(predict(q, v * NAN, 60).isApprox(q));
    assert(predict(q, v * 11, 60).isApprox(q));
    assert(std::abs(q.angularDistance(predict(q, v * 5, 60)) - .14f) < 1e-5f);
    assert(std::abs(q.angularDistance(predict(q, v, 100)) - .08f) < 1e-5f);
    std::vector<Sample> data;
    double t;
    float x, y, z, a, b, c, r;
    while (scanf("%lf%f%f%f%f%f%f%f", &t, &x, &y, &z, &a, &b, &c, &r) == 8) {
        data.push_back({t, android::media::rotationVectorToQuaternion({x,y,z}), {a,b,c}, r});
    }
    for (int ms : {0, 20, 40, 60, 80}) {
        std::vector<float> errors;
        size_t j = 0;
        for (const auto& s : data) {
            while (j < data.size() && data[j].time < s.time + .115) ++j;
            if (j == data.size()) break;
            if (data[j].time > s.time + .135 || data[j].reference != s.reference) continue;
            auto p = predict(s.pose, s.velocity, ms);
            errors.push_back(p.angularDistance(data[j].pose) * 180.f / M_PI);
        }
        if (errors.empty()) return 1;
        std::sort(errors.begin(), errors.end());
        size_t n = errors.size();
        printf("%d ms n=%zu mean=%.3f median=%.3f p95=%.3f degrees\n", ms, n,
               std::accumulate(errors.begin(), errors.end(), 0.) / n, errors[n/2],
               errors[n*95/100]);
    }
}
