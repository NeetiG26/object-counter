import sys

from counter import config

# Command-line version of /object-count:
#   python -m counter.entrypoints.main <image path> <threshold>
if __name__ == '__main__':
    img_path = sys.argv[1]
    threshold = float(sys.argv[2])
    with open(img_path, 'rb') as img:
        predictions = config.get_count_action(config.get_object_detector(), config.get_count_repo()).execute(img, threshold)

        print(predictions)
