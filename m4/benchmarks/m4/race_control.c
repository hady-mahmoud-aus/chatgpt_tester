#include <omp.h>
#include <stdio.h>
#include <stdlib.h>

/* Positive: two tasks race on shared slot 0. Negative: each task owns slot.
 * Use volatile to retain memory accesses at -O1. The taskgroup joins tasks
 * before output. No synchronization is added to the deliberately racing slot. */
int main(int argc, char **argv)
{
    if (argc != 3) return 2;
    int inject = atoi(argv[1]), threads = atoi(argv[2]), actual = 0;
    if (threads < 2 || threads > 8 || (inject != 0 && inject != 1)) return 2;
    volatile int slots[2] = {0,0};
    omp_set_dynamic(0);
    #pragma omp parallel num_threads(threads) default(none) shared(slots,inject,actual)
    {
        #pragma omp single
        {
            actual=omp_get_num_threads();
            #pragma omp taskgroup
            {
                for (int i=0;i<2;++i) {
                    #pragma omp task default(none) firstprivate(i,inject) shared(slots)
                    {
                        for (int j=0;j<10000;++j) slots[inject ? 0 : i] = j;
                    }
                }
            }
        }
    }
    printf("actual=%d slots=%d,%d\n",actual,slots[0],slots[1]);
    if (actual!=threads) return 3;
    return 0;
}
