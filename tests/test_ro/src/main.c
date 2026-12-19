// Copyright 2025-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

// This program collects 1,000,000 random bits from the ring oscillator and
// writes them to the file given as its argument, packed 32 per little-endian
// word, bit 0 first. test_hw.py expands them to one bit per byte for the
// entropy assessment.

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <assert.h>
#include <xcore/hwtimer.h>
#include "random.h"

#define N (1000000 / 32)

unsigned int data[N];

int main(int argc, char *argv[]) {
    unsigned t0 = get_reference_time();
    random_ro_init();
    for(int i = 0; i < N; i++) {
        int j = 0;
        unsigned int bits = 0;
        do {
            int bit = random_ro_get_bit();
            if (bit >= 0) {
                bits |= (unsigned)bit << j;
                j++;
            }
        } while (j != 32);
        data[i] = bits;
    }
    unsigned t1 = get_reference_time();
    printf("%u ticks, %u ticks per bit\n", t1 - t0, (t1 - t0) / (N * 32));
    FILE *fd = fopen(argv[1], "wb");
    fwrite(data, sizeof(data), 1, fd);
    fclose(fd);
    return 0;
}
