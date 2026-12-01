"""Write model inputs in WinMark's native project format, then inspect its output."""
from pathlib import Path
import struct
import sys

import numpy as np

BUILD = Path(__file__).parent
ROOT = BUILD.parent
sys.path.insert(0, str(ROOT))
import analyze


def string(value):
    raw = value.encode('cp1251')
    if len(raw) >= 255:
        return b'\xff' + struct.pack('<H', len(raw)) + raw
    return bytes([len(raw)]) + raw


def formulas(model):
    def p_sum(selected):
        return '(' + '+'.join(f'p{i}' for i in selected) + ')' if selected else '0'

    definitions = {}
    for d, (kind, capacity, route) in enumerate(model['spec']):
        i = d + 1
        local_states = [model['local'][d][0][s[d]] for s in model['states']]
        count_sum = lambda n: p_sum([j for j, (n_j, _) in enumerate(local_states) if n_j == n])
        definitions[f'Load{i}'] = f'Lambda*{route:g}*10'
        definitions[f'Busy{i}'] = f'1-{count_sum(0)}'
        definitions[f'Loss{i}'] = count_sum(capacity + 1)
        definitions[f'Queue{i}'] = '+'.join(
            f'{n-1}*{count_sum(n)}' for n in range(2, capacity + 2)) or '0'
        definitions[f'Count{i}'] = f'Queue{i}+Busy{i}'
        if kind == 'H':
            by_phase = [p_sum([j for j, (n, ph) in enumerate(local_states) if n > 0 and ph == code])
                        for code in (0, 1)]
            waiting_phase = [p_sum([j for j, (n, ph) in enumerate(local_states) if n == 1 and ph == code])
                             for code in (0, 1)]
            definitions[f'Wait{i}'] = f'({waiting_phase[0]}/Mua+{waiting_phase[1]}/Mub)/(1-Loss{i})'
            definitions[f'Flow{i}'] = f'Mua*{by_phase[0]}+Mub*{by_phase[1]}'
        else:
            wait_numerator = '+'.join(f'{n*10}*{count_sum(n)}' for n in range(1, capacity + 1))
            definitions[f'Wait{i}'] = f'({wait_numerator})/(1-Loss{i})' if wait_numerator else '0'
            definitions[f'Flow{i}'] = f'Mu*Busy{i}'
        definitions[f'Stay{i}'] = f'Wait{i}+10'
    indexes = range(1, len(model['spec']) + 1)
    for key in ('Load', 'Busy', 'Queue', 'Count', 'Flow'):
        definitions[key] = '+'.join(f'{key}{i}' for i in indexes)
    definitions['Utilization'] = f'Busy/{len(model["spec"])}'
    definitions['Loss'] = '+'.join(f'{route:g}*Loss{i}' for i, (_, _, route) in enumerate(model['spec'], 1))
    for key in ('Wait', 'Stay'):
        definitions[key] = '(' + '+'.join(f'Flow{i}*{key}{i}' for i in indexes) + ')/Flow'
    definitions['FlowFromInput'] = 'Lambda*(1-Loss)'
    definitions['QueueLittle'] = 'Flow*Wait'
    definitions['CountLittle'] = 'Flow*Stay'
    return definitions


def write_model(number):
    model = analyze.model(number)
    varied = analyze.model(number, 2 * analyze.LAMBDA)['g']
    generator = model['g']
    n = len(generator)
    definitions = formulas(model)
    elements = {'Lambda': analyze.LAMBDA, 'Mu': 1 / analyze.B}
    if number == 2:
        elements.update(Mua=analyze.PHASE_MU[0], Mub=analyze.PHASE_MU[1])
    names = list(elements)
    matrix = generator.astype('<f4')
    references = np.full((n,n), -1, dtype='<i4')
    factors = np.ones((n,n), dtype='<f4')
    for i, j in np.argwhere(generator > 0):
        rate = generator[i,j]
        source, target = model['states'][i], model['states'][j]
        if np.isclose(varied[i,j], 2 * rate, rtol=1e-10):
            name = 'Lambda'
        elif number == 2 and source[0] != target[0]:
            phase = model['local'][0][0][source[0]][1]
            name = ('Mua', 'Mub')[phase]
        else:
            name = 'Mu'
        references[i,j] = names.index(name)
        matrix[i,j] = elements[name]
        factors[i,j] = rate/elements[name]

    # Native header fields follow the reference archive saved by WinMark.
    seed = (BUILD/'wm_sample2.mrk').read_bytes()
    prefix = bytearray(seed[20:50])
    struct.pack_into('<H',prefix,14,len(elements))
    archive = bytearray(struct.pack('<HI',len(definitions),1))
    for field in ('Артем', 'Евграфов', '01.12.2026', '3309'):
        archive += string(field)
    archive += prefix
    archive += struct.pack('<H',len(elements))
    for name,value in elements.items():
        archive += string(name) + struct.pack('<fff', value, 0, 0)
    archive += struct.pack('<H',n) + matrix.tobytes() + references.tobytes() + factors.tobytes()
    archive += bytes(n * 4)
    archive += struct.pack('<4i',1,1,1,1)
    for name,value in elements.items():
        start,step = (.2,.1) if name=='Lambda' else (value,0)
        archive += struct.pack('<fff',start,value,step)
    for name,expression in definitions.items():
        archive += string(expression+'#') + string(name) + bytes(4)
    archive += seed[-84:]
    (BUILD/f'wm_model{number}.mrk').write_bytes(archive)
    print(number,n,len(definitions),len(archive))


if __name__ == '__main__':
    for system in (1, 2):
        write_model(system)
