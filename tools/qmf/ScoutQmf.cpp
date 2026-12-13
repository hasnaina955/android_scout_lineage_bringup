#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <initializer_list>
// Diagnostic for exactly one Scout DD+ build. Run only via test.sh.
// Synthetic center-channel QMF input. No playback, Binder or effect control.
static void *lib;
constexpr int noPose = 99999;
constexpr int sweep = 99998;
static unsigned baseline;
static int16_t reference[60][512];
static const char *library;
static bool updated;
template <typename T> T symbol(const char *name) {
  auto f = dlsym(lib, name);
  if (!f) {
    puts(dlerror());
    exit(1);
  }
  return reinterpret_cast<T>(f);
}
alignas(64) unsigned char obj[4096];
template <class T> T field(unsigned off) {
  T t;
  memcpy(&t, obj + off, sizeof(t));
  return t;
}
int test(int yaw, int input, bool wrapper, bool disable = false) {
  setbuf(stdout, nullptr);
  lib = dlopen(library, RTLD_NOW);
  if (!lib) {
    puts(dlerror());
    return 1;
  }
  symbol<void (*)(void *, bool, bool, bool, const char *)>(
      "_ZN5dolby11Dap2ProcessC1EbbbPKc")(obj, false, true, true, "ScoutQmf");
  int init = symbol<int (*)(void *)>("_ZN5dolby11Dap2Process4initEv")(obj);
  printf("init %d\n", init);
  if (init)
    return 2;
  auto config = symbol<int (*)(void *, int, int, int, int, int)>(
      "_ZN5dolby11Dap2Process9configureEii14audio_format_t20audio_channel_mask_"
      "tS2_");
  int rc = config(obj, 0, 48000, 0, input, 3);
  printf("configure %d context %d input %#x\n", rc,
         field<void *>(0x30) != nullptr, field<int>(0x100));
  if (rc || !field<void *>(0x30))
    return 3;
  int dom[] = {1, 1, 2}, hvm = 2;
  auto param = symbol<int (*)(void *, int, const int *, int)>(
      "_ZN5dolby11Dap2Process8setParamEiPKii");
  param(obj, 0x6d6f64, dom, 3);
  param(obj, 0x6d7668, &hvm, 1);
  printf("mode=%d\n", field<int>(0xc8));
  if (field<int>(0xc8) != 9)
    return 5;
  int pose[] = {yaw == sweep ? 0 : yaw, 0, 0};
  auto setHT = symbol<int (*)(void *, int, const void *, size_t)>(
      "_ZN5dolby11Dap2Process10setHTParamEiPKvm");
  auto render = symbol<int (*)(void *, void *, void *, int)>(
      "_ZN5dolby11Dap2Process10processQmfEP12clvec_bufferPNS_"
      "14BufferProviderEi");
  if (wrapper && yaw != noPose) {
    int enable = 1;
    if (setHT(obj, 0x200, &enable, sizeof(enable)) ||
        setHT(obj, 0x201, pose, sizeof(pose)) || field<int>(0x2e0) != pose[0])
      return 10;
    if (disable) {
      enable = 0;
      if (setHT(obj, 0x200, &enable, sizeof(enable)))
        return 12;
    }
  }
  auto prep = symbol<int (*)(void *, void *, int, void *, void *, void *, int *,
                             void *, int, int)>("dap_cpdp_prepare_cqmf");
  auto ctx = field<unsigned char *>(0x30);
  alignas(64) static int qmf[1024] = {};
  qmf[0] = __builtin_popcount(input);
  qmf[1] = 4;
  alignas(64) static float bins[12][32][128];
  alignas(64) unsigned char provider[512] = {};
  alignas(64) int16_t pcm[8192] = {};
  auto buf = symbol<void (*)(void *, void *, int)>(
      "_ZN5dolby22UdcAudioBufferProvider3setEPvi");
  symbol<void (*)(void *)>("_ZN5dolby14BufferProviderC2Ev")(provider);
  symbol<void (*)(void *, int, unsigned, unsigned)>(
      "_ZN5dolby22UdcAudioBufferProvider9configureE14audio_format_tjj")(
      provider, 1, 2, 2);
  struct Result {
    int values[32];
  };
  auto process = symbol<Result (*)(void *, void *, void *)>("dap_cpdp_process");
  qmf[2] = 64;
  static float *planes[12][32];
  static float **rows[12];
  for (int j = 0; j < 12; j++) {
    rows[j] = planes[j];
    for (int k = 0; k < 32; k++)
      planes[j][k] = bins[j][k];
  }
  float ***data = rows;
  memcpy(qmf + 4, &data, sizeof(data));
  qmf[6] = 12;
  qmf[7] = 24;
  qmf[8] = 64;
  long long energy[2] = {};
  unsigned hash = 0;
  for (int k = 0; k < 60; k++) {
    if (yaw == sweep) {
      // Exercise changes in the same renderer, including returning to center.
      pose[0] = k < 20 ? 4096 : k < 40 ? -4096 : 0;
      pose[1] = (k % 9 - 4) * 128;
      pose[2] = (k % 7 - 3) * 64;
      if (wrapper && setHT(obj, 0x201, pose, sizeof(pose)))
        return 15;
    }
    memset(bins, 0, sizeof(bins));
    bins[2][0][4] = 0.002f;
    buf(provider, pcm, 256);
    if (wrapper) {
      // Index 6 selects no metadata, matching the direct test below.
      if (render(obj, qmf, provider, 6) != 0)
        return 11;
    } else {
      int n = prep(ctx, qmf, field<int>(0x100), nullptr, field<void *>(0x78),
                   nullptr, yaw == noPose ? nullptr : pose, nullptr, 0, 0);
      if (n != 2)
        return 4;
      process(ctx, provider + 8, field<void *>(0x48));
    }
    if (!k) {
      int matrix[9];
      memcpy(matrix, ctx + 0x1c60, sizeof(matrix));
      printf("wrapper=%d yaw=%d matrix", wrapper, yaw);
      for (int f : matrix)
        printf(" %d", f);
      puts("");
    }
    if (!wrapper) {
      memcpy(reference[k], pcm, sizeof(reference[k]));
    } else if (updated && !disable &&
               memcmp(reference[k], pcm, sizeof(reference[k])) != 0) {
      fprintf(stderr, "PCM mismatch at block %d\n", k);
      return 13;
    }
    for (int i = 0; i < 512; i++) {
      energy[i % 2] += pcm[i] * pcm[i];
      hash = 31 * hash + pcm[i];
    }
  }
  printf("L=%lld R=%lld hash=%x\n", energy[0], energy[1], hash);
  symbol<void (*)(void *)>("_ZN5dolby14BufferProviderD2Ev")(provider);
  symbol<void (*)(void *)>("_ZN5dolby11Dap2ProcessD1Ev")(obj);
  if (!energy[0] || !energy[1])
    return 6;
  if (yaw == noPose && !wrapper)
    baseline = hash;
  else if ((disable || (wrapper && !updated) || !yaw) && hash != baseline)
    return 7;
  else if (!wrapper && yaw == sweep && hash == baseline)
    return 16;
  else if (!wrapper && yaw == 4096 && energy[0] < 4 * energy[1])
    return 8;
  else if (!wrapper && yaw == -4096 && energy[1] < 4 * energy[0])
    return 9;
  dlclose(lib);
  return 0;
}
int main(int argc, char **argv) {
  if (argc != 3)
    return 14;
  library = argv[1];
  updated = !strcmp(argv[2], "updated");
  for (int input : {0x3f, 0x2d63f}) {
    for (int y : {noPose, 0, 4096, -4096, sweep}) {
      // Save direct output first, then require exact agreement for each block.
      for (bool wrapper : {false, true}) {
        memset(obj, 0, sizeof(obj));
        int rc = test(y, input, wrapper);
        if (rc)
          return rc;
      }
    }
    memset(obj, 0, sizeof(obj));
    int rc = test(4096, input, true, true);
    if (rc)
      return rc;
  }
  printf("PASS %s\n", argv[2]);
}
