#include "iot_device.hpp"

#include <curl/curl.h>
#include <iostream>
#include <string>

using std::cin;
using std::cout;
using std::endl;
using std::string;

namespace
{
    const string kDefaultConfigPath = "device_config.cfg";
    const double kDemoDurationSec = 1.0;
    const double kDemoDistanceMeters = 1.0;

    void print_menu ()
    {
        cout << endl;
        cout << "[Menu] === Drift-Bench ESP32 IoT Client ===" << endl;
        cout << "[Menu] 1. Show device status and NVS configuration" << endl;
        cout << "[Menu] 2. Apply BLE configuration command (SET key=value)" << endl;
        cout << "[Menu] 3. Run static zero-bias calibration (and upload)" << endl;
        cout << "[Menu] 4. Run experiment and upload telemetry to server" << endl;
        cout << "[Menu] 5. Offline buffer demo (acquire without upload, then flush)" << endl;
        cout << "[Menu] 6. Switch power mode (active / light_sleep / deep_sleep)" << endl;
        cout << "[Menu] 7. Reboot device (reload NVS config, clear volatile buffers)" << endl;
        cout << "[Menu] 8. Factory reset (restore default settings)" << endl;
        cout << "[Menu] 0. Exit" << endl;
        cout << "[Menu] Select option: ";
    }

    int run_demo_cycle (IotDevice* device)
    {
        if (device == nullptr)
        {
            return 1;
        }

        if (!device->run_static_calibration(true))
        {
            return 1;
        }

        if (!device->acquire_run_into_buffer(kDemoDurationSec, kDemoDistanceMeters, true))
        {
            return 1;
        }

        if (!device->flush_buffer_to_server("IoT ESP32 demo run 1.0 m"))
        {
            return 1;
        }

        return 0;
    }

    int run_offline_demo (IotDevice* device)
    {
        if (device == nullptr)
        {
            return 1;
        }

        device->run_static_calibration(false);
        device->acquire_run_into_buffer(kDemoDurationSec, kDemoDistanceMeters, true);
        device->print_status();
        return 0;
    }

    void run_interactive_console (IotDevice* device)
    {
        if (device == nullptr)
        {
            return;
        }

        string choice;

        while (true)
        {
            print_menu();

            if (!std::getline(cin, choice))
            {
                break;
            }

            if (choice == "0")
            {
                cout << "[Power] Shutting down IoT client" << endl;
                break;
            }
            else if (choice == "1")
            {
                device->print_status();
            }
            else if (choice == "2")
            {
                cout << "[BLE] Enter command (example: SET sampling_rate_hz=200): ";
                string ble_cmd;

                if (std::getline(cin, ble_cmd))
                {
                    string reply;

                    if (device->handle_ble_command(ble_cmd, &reply))
                    {
                        cout << "[BLE] OK: " << reply << endl;
                    }
                    else
                    {
                        cout << "[Failure] BLE error: " << reply << endl;
                    }
                }
            }
            else if (choice == "3")
            {
                device->run_static_calibration(true);
            }
            else if (choice == "4")
            {
                if (device->acquire_run_into_buffer(kDemoDurationSec, kDemoDistanceMeters, true))
                {
                    device->flush_buffer_to_server("IoT ESP32 interactive run 1.0 m");
                }
            }
            else if (choice == "5")
            {
                cout << "[Buffer] Simulating Wi-Fi outage: buffering telemetry locally..." << endl;
                device->acquire_run_into_buffer(kDemoDurationSec, kDemoDistanceMeters, true);
                cout << "[Buffer] Press Enter to simulate Wi-Fi recovery and flush buffer...";
                string pause_line;
                std::getline(cin, pause_line);
                device->flush_buffer_to_server("IoT ESP32 buffered recovery run");
            }
            else if (choice == "6")
            {
                cout << "[Power] Enter mode (active / light_sleep / deep_sleep): ";
                string mode_text;

                if (std::getline(cin, mode_text))
                {
                    PowerMode mode = PowerMode::ACTIVE;

                    if (parse_power_mode(mode_text, &mode))
                    {
                        device->set_power_mode(mode);
                    }
                    else
                    {
                        cout << "[Failure] Unknown power mode: " << mode_text << endl;
                    }
                }
            }
            else if (choice == "7")
            {
                device->reboot();
            }
            else if (choice == "8")
            {
                device->factory_reset();
            }
            else
            {
                cout << "[Failure] Unknown menu option: " << choice << endl;
            }
        }
    }
}

int main (int argc, char* argv[])
{
    curl_global_init(CURL_GLOBAL_DEFAULT);

    string config_path = kDefaultConfigPath;
    IotDevice device(config_path);
    device.boot();

    int exit_code = 0;

    if (argc > 1)
    {
        string arg = argv[1];

        if (arg == "--demo-run")
        {
            exit_code = run_demo_cycle(&device);
        }
        else if (arg == "--offline-demo")
        {
            exit_code = run_offline_demo(&device);
        }
        else if (arg == "--status")
        {
            device.print_status();
        }
        else if (arg == "--reset")
        {
            exit_code = device.factory_reset() ? 0 : 1;
        }
        else if (arg == "--ble" && argc > 2)
        {
            string reply;
            bool ok = device.handle_ble_command(argv[2], &reply);

            if (ok)
            {
                cout << "[BLE] OK: " << reply << endl;
                device.print_status();
            }
            else
            {
                cout << "[Failure] BLE error: " << reply << endl;
                exit_code = 1;
            }
        }
        else
        {
            cout << "[Usage] drift_bench_iot [--demo-run | --offline-demo | --status | --reset | --ble \"SET key=value\"]" << endl;
            exit_code = 1;
        }
    }
    else
    {
        run_interactive_console(&device);
    }

    curl_global_cleanup();
    return exit_code;
}
