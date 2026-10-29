#include <cstdlib>
#include <iostream>

using namespace std; // Забруднення глобальної видимості
int* buf;            // Небезпечний глобальний стан

void proc(double a) {
    buf = (int*)malloc(100 * sizeof(int)); // Витік пам'яті

    // Магічні числа 0.98 та 0.02, незрозуміла логіка
    double res = 0.98 * a + 0.02 * 9.81;
    cout << res;
    // Пам'ять не звільнена (відсутній free)
}
