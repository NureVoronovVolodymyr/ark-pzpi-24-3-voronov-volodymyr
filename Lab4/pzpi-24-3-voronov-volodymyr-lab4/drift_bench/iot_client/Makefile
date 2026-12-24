CXX := g++
CXXFLAGS := -std=c++17 -Wall -Wextra -Werror -O2
LDFLAGS := -lcurl

APP_TARGET := drift_bench_iot
TEST_TARGET := test_iot_client

CORE_SRCS := config.cpp telemetry.cpp http_client.cpp iot_device.cpp
APP_SRCS := $(CORE_SRCS) main.cpp
TEST_SRCS := $(CORE_SRCS) tests/test_iot_client.cpp

.PHONY: all test clean

all: $(APP_TARGET)

$(APP_TARGET): $(APP_SRCS)
	$(CXX) $(CXXFLAGS) -o $@ $(APP_SRCS) $(LDFLAGS)

$(TEST_TARGET): $(TEST_SRCS)
	$(CXX) $(CXXFLAGS) -I. -o $@ $(TEST_SRCS) $(LDFLAGS)

test: $(TEST_TARGET)
	./$(TEST_TARGET)

clean:
	rm -f $(APP_TARGET) $(TEST_TARGET) *.o device_config.cfg
