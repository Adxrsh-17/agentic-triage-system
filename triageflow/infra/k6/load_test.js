import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '30s', target: 20 },  // Ramp-up to 20 concurrent nurses
    { duration: '1m', target: 50 },   // Stress load at 50 concurrent triage sessions
    { duration: '30s', target: 0 },   // Ramp-down
  ],
  thresholds: {
    http_req_duration: ['p(95)<100'], // 95% of triage requests must complete under 100ms
    http_req_failed: ['rate<0.01'],   // Error rate must remain under 1%
  },
};

const BASE_URL = __ENV.TARGET_URL || 'http://localhost:8000/api/v1';

export default function () {
  // 1. Health check probe
  const healthRes = http.get(`${BASE_URL.replace('/api/v1', '')}/health`);
  check(healthRes, {
    'health status is 200': (r) => r.status === 200,
  });

  // 2. Submit synthetic clinical intake
  const payload = JSON.stringify({
    patient_id: 'pt-load-test',
    chief_complaint: 'Crushing chest pain radiating to left arm with diaphoresis',
    vitals: {
      heart_rate: 108,
      systolic_bp: 152,
      oxygen_saturation: 95,
      respiratory_rate: 20,
    },
    comorbidities: ['Hypertension'],
  });

  const params = {
    headers: {
      'Content-Type': 'application/json',
      'X-Request-ID': `k6-${__VU}-${__ITER}`,
    },
  };

  const enqueueRes = http.post(`${BASE_URL}/triage/enqueue`, payload, params);
  check(enqueueRes, {
    'triage job accepted 202': (r) => r.status === 202,
    'job_id returned': (r) => JSON.parse(r.body).job_id !== undefined,
  });

  sleep(1);
}
