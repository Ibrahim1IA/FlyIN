
if __name__ == "__main__":
    main_data = "roof1 3 4"
    main_data_v = main_data.split()

    if len(main_data_v) != 3:
        raise Exception(f"Missing required values for")

    name, x, y = main_data_v
    print(name, x)