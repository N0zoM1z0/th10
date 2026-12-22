"""Bind reviewed one-state worker-member cleanups without changing codegen.

The named parent, complete24-byte PDB region, saved-this+4/member protocol,
immutable one-state28-byte metadata and real complete16-byte worker destructor
must agree in both images. This grants handler address identity only.
"""
from pathlib import Path
import struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_EAX, X86_REG_EBP, X86_REG_ECX
from linked_image import LinkedImageError, map_statics, pdb_section_contributions, linked_functions, linked_code_fields

TARGET_FRAME_HANDLER = 0x0046276D
TARGET_DESTRUCTOR = 0x0044C130
TARGET_STOP = 0x0044C150
TARGET_VTABLE = 0x004703E4
PARENT_SYMBOL = '??0EndingTextVmView@@QAE@PAE@Z'
PARENT_MEMBERS = {
    PARENT_SYMBOL: 0xd0,
    '??1FrontEndControllerView@@QAE@XZ': 0x5ab0,
    '??1SptTestView@@QAE@XZ': 0x10,
}
# Offset of the handler immediate in the parent prologue. Most parents push it
# first (push -1; push handler); SptTestView loads fs:[0] before the pushes.
HANDLER_FIELD_OFFSETS = {'??1SptTestView@@QAE@XZ': 9}


def cleanup_bytes(member_offset):
    """mov ecx,[ebp+4]; add ecx,member (imm8 or imm32); jmp destructor."""
    return 11 if -0x80 <= member_offset < 0x80 else 14
STOP_SYMBOL = '?Stop@ScriptViewerWorkerView@@QAEXXZ'
VTABLE_SYMBOL = '??_7ScriptViewerWorkerView@@6B@'
DESTRUCTOR_SYMBOL = '??1ScriptViewerWorkerView@@UAE@XZ'


def require(condition, message):
    if not condition: raise LinkedImageError('worker-member EH: ' + message)


def worker_member_eh_selector(unit, field):
    if 'worker_member_eh_handler' not in field: return False
    require(field['worker_member_eh_handler'] is True, 'explicit true opt-in required')
    require(unit.get('artifact_kind') == 'linked-pe', 'linked-pe required')
    require(unit.get('symbol') in PARENT_MEMBERS, 'unsupported parent')
    require(field.get('type') == 'DIR32' and not field.get('local', False)
            and field.get('addend', 0) == 0
            and int(field.get('width', 4)) == 4
            and int(field.get('offset', 3)) == HANDLER_FIELD_OFFSETS.get(unit.get('symbol'), 3)
            and 'allocation_eh_handler' not in field and 'stack_file_eh_handler' not in field
            and not any(k.startswith('static_') for k in field), 'separate DIR32 entry required')
    require(field.get('symbol') == '__ehhandler$' + str(unit.get('symbol')), 'parent symbol differs')
    return True


def address_for(publics, aliases, semantic):
    symbol = aliases.get(semantic, semantic)
    addresses = {int(row['address']) for row in publics if row['symbol'] == symbol}
    require(len(addresses) == 1, 'runtime symbol is absent or ambiguous: ' + semantic)
    return next(iter(addresses))


def section_range(image, address, size, code):
    spans = [s for s in image.sections if image.image_base+s.rva <= address
             and address+size <= image.image_base+s.rva+s.virtual_size]
    require(len(spans) == 1, 'range is outside a unique section')
    flags = spans[0].characteristics
    require(flags & 0x40000000 and not flags & 0x80000000, 'immutable readable section required')
    require(bool(flags & 0x20000000) == code, 'code/data section role differs')


def protocol(image, handler, frame_handler, destructor, member_offset):
    cleanup = cleanup_bytes(member_offset)
    section_range(image, handler-cleanup, cleanup+10, True)
    decoder = Cs(CS_ARCH_X86, CS_MODE_32); decoder.detail = True
    instructions = list(decoder.disasm(image.read_address(handler, 10), handler))
    require(len(instructions) == 2 and [i.size for i in instructions] == [5,5]
            and instructions[0].mnemonic == 'mov'
            and instructions[0].operands[0].reg == X86_REG_EAX
            and instructions[0].operands[1].type == X86_OP_IMM
            and instructions[1].mnemonic == 'jmp'
            and instructions[1].operands[0].type == X86_OP_IMM
            and instructions[1].operands[0].imm == frame_handler, 'handler/frame-handler protocol differs')
    info = instructions[0].operands[1].imm
    section_range(image, info, 28, False)
    header = struct.unpack('<7I', image.read_address(info,28))
    require((header[0],header[1],*header[3:]) ==
            (0x19930520,1,0,0,0,0), 'FuncInfo is not the supported one-state shape')
    section_range(image, header[2], 8, False)
    state, action = struct.unpack('<iI',image.read_address(header[2],8))
    require(state == -1 and action == handler-cleanup, 'unwind state/action differs')
    action_code = list(decoder.disasm(image.read_address(action,cleanup),action))
    require(len(action_code) == 3 and [i.size for i in action_code] == [3,cleanup-8,5]
            and [i.mnemonic for i in action_code] == ['mov','add','jmp'], 'cleanup instruction shape differs')
    load, member, tail = action_code
    require(load.operands[0].reg == X86_REG_ECX and load.operands[1].type == X86_OP_MEM
            and load.operands[1].mem.base == X86_REG_EBP and load.operands[1].mem.index == 0
            and load.operands[1].mem.disp == 4
            and member.operands[0].reg == X86_REG_ECX
            and member.operands[1].type == X86_OP_IMM and member.operands[1].imm == member_offset
            and tail.operands[0].type == X86_OP_IMM and tail.operands[0].imm == destructor,
            'saved-this/member/destructor-tail protocol differs')
    return {'handler':hex(handler),'unwind_action':hex(action),'func_info':hex(info),
            'unwind_map':hex(header[2]),'saved_this_offset':4,'member_offset':member_offset,
            'region_bytes':cleanup+10,'unwind_states':1,'func_info_bytes':28}


def destructor_identity(unit, directory, publics, aliases):
    require(DESTRUCTOR_SYMBOL not in aliases, 'destructor cannot be a diagnostic anchor')
    sources = [str(unit.get('source', '')), *map(str, unit.get('support_sources', []))]
    selections = [(i, source) for i, source in enumerate(sources) if Path(source).name == 'ScriptViewerWorker.cpp']
    require(len(selections) == 1, 'one ScriptViewerWorker source required in the declared context')
    index, source = selections[0]
    kind = 'normal' if source in unit.get('normal_support_sources', []) else 'ltcg'
    expected_object = 'source.ltcg.obj' if index == 0 else f'support-{index-1:02}-ScriptViewerWorker.{kind}.obj'
    functions = linked_functions(directory/'source.exe',directory/'source.map',directory/'source.pdb')['functions']
    rows = [f for f in functions if f['symbol'] == DESTRUCTOR_SYMBOL]
    require(len(rows) == 1 and rows[0]['size'] == 16
            and rows[0]['map_object'] == expected_object,
            'complete qualified16-byte destructor contribution required')
    function = rows[0]
    address = address_for(publics,aliases,DESTRUCTOR_SYMBOL)
    require(int(function['address'],0) == address, 'destructor public/PDB entry differs')
    stops = [f for f in functions if f['symbol'] == STOP_SYMBOL]
    require(len(stops) == 1 and stops[0]['size'] == 101
            and stops[0]['map_object'] == expected_object
            and int(stops[0]['address'],0) == address_for(publics,aliases,STOP_SYMBOL),
            'complete qualified101-byte Stop contribution required')
    return address, function


def destructor_bytes(image, target, address, publics, aliases):
    require(STOP_SYMBOL not in aliases and VTABLE_SYMBOL not in aliases,
            'cleanup dependencies cannot be diagnostic anchors')
    section_range(image,address,16,True)
    section_range(target,TARGET_DESTRUCTOR,16,True)
    links = linked_code_fields(image,publics,address,16)
    require(links['normalization_complete'] and
            {(f['offset'],f['width'],f['type']) for f in links['fields']} ==
            {(5,4,'DIR32'),(10,4,'REL32')}, 'complete destructor field inventory differs')
    raw = bytearray(image.read_address(address,16))
    require(struct.unpack_from('<I',raw,5)[0] == address_for(publics,aliases,VTABLE_SYMBOL),
            'destructor vtable binding differs')
    require(address+14+struct.unpack_from('<i',raw,10)[0] == address_for(publics,aliases,STOP_SYMBOL),
            'destructor Stop binding differs')
    struct.pack_into('<I',raw,5,TARGET_VTABLE)
    struct.pack_into('<i',raw,10,TARGET_STOP-(TARGET_DESTRUCTOR+14))
    require(bytes(raw) == target.read_address(TARGET_DESTRUCTOR,16),
            'complete destructor bytes differ')
    return {'bytes':16,'fields':2,'result':'exact',
            'vtable_symbol':VTABLE_SYMBOL,'stop_symbol':STOP_SYMBOL}


def worker_member_eh_target(unit, field, directory, image, publics, aliases,
                         target, parent, observed_address):
    require(worker_member_eh_selector(unit,field), 'missing selector')
    require(parent.get('symbol') == unit.get('symbol'), 'PDB parent symbol differs')
    statics = map_statics(directory/'source.map')
    rows = [r for r in statics if r['symbol'] == field['symbol']]
    require(len(rows) == 1, 'named MAP handler is absent or ambiguous')
    row = rows[0]; address = int(row['address'])
    require(sum(r['section_number'] == row['section_number'] and r['section_offset'] == row['section_offset'] for r in statics+publics) == 1, 'MAP handler start is aliased')
    require(address == observed_address, 'operand does not name the parent handler')
    require('f' in row['flags'] and row['flags'][1:] == ['CIL','library:','CIL']
            and row['object'] == 'module', 'MAP generated-handler producer differs')
    section = image.section(int(row['section_number']))
    require(image.image_base+section.rva+int(row['section_offset']) == address, 'MAP location differs')
    pdb = pdb_section_contributions(directory/'source.pdb')
    matches = [r for r in pdb['contributions'] if r['section_number'] == row['section_number']
               and r['section_offset'] <= row['section_offset']
               and row['section_offset']+10 <= r['section_offset']+r['size']]
    require(len(matches) == 1, 'generated region lacks a unique PDB contribution')
    contribution = matches[0]
    require(int(contribution['characteristics']) & 0x20000020 == 0x20000020, 'PDB generated region is not code')
    cleanup = cleanup_bytes(PARENT_MEMBERS[unit['symbol']])
    require(contribution['section_offset']+cleanup == row['section_offset'] and contribution['size'] == cleanup+10,
            f'generated contribution is not the complete {cleanup+10}-byte region')
    require(contribution['module_index'] == parent['pdb_module_index']
            and str(contribution['object']).lower() == str(parent['pdb_object']).lower(), 'handler leaves its parent PDB object')
    modules = [m for m in pdb['modules'] if m['index'] == contribution['module_index']]
    require(len(modules) == 1 and str(modules[0]['object']).lower() == str(parent['pdb_object']).lower(),
            'parent PDB module differs')
    destructor, cleanup = destructor_identity(unit,directory,publics,aliases)
    cleanup_proof = destructor_bytes(image,target,destructor,publics,aliases)
    member_offset = PARENT_MEMBERS[unit['symbol']]
    candidate_protocol = protocol(image,address,address_for(publics,aliases,'___CxxFrameHandler'),destructor,member_offset)
    target_protocol = protocol(target,int(field['target']),TARGET_FRAME_HANDLER,TARGET_DESTRUCTOR,member_offset)
    return {'symbol':field['symbol'],'parent_symbol':unit['symbol'],
            'pdb_module_index':contribution['module_index'],'cleanup_symbol':DESTRUCTOR_SYMBOL,
            'cleanup_owner':cleanup,'cleanup_proof':cleanup_proof,'candidate':candidate_protocol,
            'target':target_protocol,'authority':'address binding only; no generated-code/runtime credit'}
