from .seal import BASE,sha


def main():
    lines=(BASE/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines()
    for line in lines:
        h,name=line.split('  ',1)
        file=(BASE/name).resolve()
        if not file.is_relative_to(BASE) or not file.is_file() or sha(file)!=h:
            raise ValueError(f'checksum mismatch: {name}')
    print('SHA256 passed:',len(lines))


if __name__=='__main__':
    main()
