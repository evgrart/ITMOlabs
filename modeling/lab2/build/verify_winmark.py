"""Compare WinMark's native project and exported tables with the lab model."""
import re
import struct

import numpy as np
from PIL import Image

from winmark_native import ROOT, analyze, formulas


def get_matrix(path):
    raw = path.read_bytes()
    offset = 6

    def read_string():
        nonlocal offset
        size = raw[offset]
        start = offset + 1
        offset = start + size
        return raw[start:offset].decode('cp1251')

    for _ in range(4):
        read_string()
    offset += 30
    count, = struct.unpack_from('<H', raw, offset)
    offset += 2
    elements = []
    for _ in range(count):
        read_string()
        value, _, _ = struct.unpack_from('<fff',raw,offset)
        elements.append(value)
        offset += 12
    n, = struct.unpack_from('<H', raw, offset)
    offset += 2
    rates = np.frombuffer(raw, '<f4', n*n, offset).reshape(n,n).astype(float)
    refs = np.frombuffer(raw, '<i4', n*n, offset + 4*n*n).reshape(n,n)
    factors = np.frombuffer(raw, '<f4', n*n, offset + 8*n*n).reshape(n,n)
    probabilities = np.frombuffer(raw, '<f4', n, offset + 12*n*n)
    for ref, value in enumerate(elements):
        mask = refs == ref
        rates[mask] = value * factors[mask].astype(float)
    return rates, probabilities


def expected(number, arrival):
    model = analyze.model(number, arrival)
    keys = dict(Load='load', Busy='busy', Queue='queue', Count='number',
                Flow='throughput', Loss='loss', Wait='wait', Stay='sojourn')
    values = {name:model['total'][key] for name,key in keys.items()}
    values.update({f'{name}{i}': d[key] for i,d in enumerate(model['metrics'],1) for name,key in keys.items()})
    values['Utilization'] = model['total']['utilization']
    values['FlowFromInput'] = values['Flow']
    values['QueueLittle'] = values['Queue']
    values['CountLittle'] = values['Count']
    return model, values


def compare(values, reference, tolerance):
    assert values.keys() == reference.keys()
    errors = {key:abs(values[key] - reference[key]) for key in values}
    key = max(errors, key=errors.get)
    assert errors[key] < tolerance, (key, values[key], reference[key], errors[key])
    return errors[key]


def verify(number, folder=None):
    folder = folder or ROOT/'winmark'/f'system{number}'
    report = folder/f'winmark{number}.htm'
    raw_html = report.read_bytes()
    normalized = b'<meta charset="utf-8">' in raw_html
    html = raw_html.decode('utf-8' if normalized else 'cp1251')
    assert not re.search(r'\b(Error|Indefinite|nan|inf)\b',html,re.I)
    model, base = expected(number, .4)
    rates, probabilities = get_matrix(folder/f'system{number}.mrk')
    assert np.max(abs(rates-model['g'])) < 1e-7
    assert np.max(abs(probabilities-model['p'])) < 6e-7
    base_numbers = {name:float(value) for name,value in re.findall(
        r'(?:<P>|<br>)([A-Za-z][A-Za-z0-9]*) = [^<]+? = ([-\d.]+)(?=<br>)',html)}
    base_p = {name:float(value) for name,value in re.findall(r'(?:<P>|<br>)(p\d+) = ([-\d.]+)(?=<br>)',html)}
    assert base.keys() == formulas(model).keys()
    base_error = compare(base_numbers, base, 1.5e-5)
    p_error = compare(base_p, {f'p{i}':p for i,p in enumerate(model['p'])},7e-7)
    swept = {name:[float(v) for v in cells.split('<TD>')[1:]] for name,cells in re.findall(
        r'<TR><TH>([A-Za-z][A-Za-z0-9]*)(<TD>[-\d.<>TD]+?)(?=<TR>|</TABLE>)', html)}
    assert swept.pop('Lambda') == [.2,.3,.4,.5,.6]
    prob_keys = {f'p{i}' for i in range(len(model['p']))}
    assert swept.keys() == base.keys() | prob_keys
    max_error = base_error
    for index, arrival in enumerate((.2,.3,.4,.5,.6)):
        vary_model, vary = expected(number, arrival)
        max_error = max(max_error, compare({key:swept[key][index] for key in vary}, vary, 1.5e-5))
        p_error = max(p_error, compare({key:swept[key][index] for key in prob_keys},
            {f'p{i}':p for i,p in enumerate(vary_model['p'])},7e-7))
    print(f'System {number}: {len(base)} characteristics, {len(base_p)} probabilities, 5 sweep points')
    print(f'Maximum absolute differences: probabilities={p_error:.3g}, characteristics={max_error:.3g}')
    print('Throughput:', base_numbers['Flow'], 'Loss:', base_numbers['Loss'], 'Mean wait:', base_numbers['Wait'])

    if normalized:
        return
    with Image.open(folder/'throughput.BMP') as graph:
        graph.save(folder/'throughput.png')
    html = html.replace('<HEAD>', '<HEAD><meta charset="utf-8">', 1)
    html, count = re.subn(r'(?<=<IMG SRC=")[^"]+throughput\.BMP', 'throughput.png', html, flags=re.I)
    assert count == 1
    report.write_text(html, encoding='utf-8')


if __name__ == '__main__':
    for system in (1,2):
        verify(system)
