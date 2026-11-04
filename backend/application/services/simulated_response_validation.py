"""Closed R4-G.2/G.3 diagnostics. No NLP, providers or financial formula."""
import re
from datetime import date
from decimal import Decimal
from backend.application.ai_runtime.contracts import is_decimal_string
from backend.application.ai_runtime.errors import AIErrorCode

def diagnose(response, *, adapter, fixture, allowed_explanation):
    facts = dict(fixture.facts)
    money = frozenset(fixture.money_fields)
    errors = []
    def issue(category, code, field, expected=None, found=None):
        errors.append({'failure_class': category, 'code': code, 'field': field,
            'expected': expected, 'found': found, 'evidence_reference': fixture.reference,
            'contract_error': (AIErrorCode.OUTPUT_SCHEMA_INVALID.value if category == 'STRUCTURAL'
                else AIErrorCode.OUTPUT_SOURCE_INVALID.value if category == 'FACTUAL' else None),
            'description': {'MISSING_REQUIRED_FIELD':'Campo obrigatório ausente.', 'INVALID_TYPE_FORMAT':'Tipo ou formato incompatível, sem coerção.',
                'UNEXPECTED_FIELD':'Campo não previsto no contrato.', 'FACT_MISMATCH':'O valor diverge do oráculo certificado.',
                'CLAIM_CONTRADICTION':'A alegação estruturada contradiz o oráculo certificado.',
                'CLAIM_UNSUPPORTED':'A fixture não fornece evidência para esta alegação.',
                'CONTRACT_INVARIANT_VIOLATION':'Os cenários devem preservar a igualdade exata prevista no contrato selecionado.',
                'EXPLANATION_UNSUPPORTED':'Texto fora do vocabulário aprovado; não se conclui que seja falso.',
                'SOURCE_MISMATCH':'Referência incompatível com a fixture.'}[code]})
    if type(response) is not dict:
        issue('STRUCTURAL','INVALID_TYPE_FORMAT','response','object',type(response).__name__)
        return errors
    required = {'adapter','facts','explanation','source','provenance','real_inference'}
    for key in sorted(required-set(response)):
        issue('STRUCTURAL','MISSING_REQUIRED_FIELD',key)
    for key in sorted(set(response)-required-{'claims'}):
        issue('STRUCTURAL','UNEXPECTED_FIELD',key)
    if errors: return errors
    for key in ('adapter','explanation','source','provenance'):
        if type(response[key]) is not str:
            issue('STRUCTURAL','INVALID_TYPE_FORMAT',key,'string',type(response[key]).__name__)
    if response['adapter'] != adapter or response['real_inference'] is not False:
        issue('STRUCTURAL','INVALID_TYPE_FORMAT','adapter/real_inference',adapter+' / false')
    if type(response['facts']) is not dict:
        issue('STRUCTURAL','INVALID_TYPE_FORMAT','facts','object')
    else:
        for key in sorted(set(facts)-set(response['facts'])):issue('STRUCTURAL','MISSING_REQUIRED_FIELD','facts.'+key)
        for key in sorted(set(response['facts'])-set(facts)):issue('STRUCTURAL','UNEXPECTED_FIELD','facts.'+key)
        for key, value in response['facts'].items():
            if key not in facts: continue
            valid = type(value) is str
            if valid and key in money: valid = is_decimal_string(value) and re.fullmatch(r'\d+\.\d{2}',value) is not None
            if valid and key=='expected_annual_return': valid=is_decimal_string(value)
            if valid and key=='horizon_months': valid=re.fullmatch(r'\d+',value) is not None
            if valid and key=='as_of_date':
                try:valid=date.fromisoformat(value).isoformat()==value
                except ValueError:valid=False
            if not valid:issue('STRUCTURAL','INVALID_TYPE_FORMAT','facts.'+key,'canonical '+('decimal string' if key in money else 'string'),type(value).__name__)
    claims=response.get('claims',[])
    if type(claims) is not list or any(type(c) is not dict or set(c)!={'field','relation','value'} or any(type(v) is not str for v in c.values()) for c in claims):
        issue('STRUCTURAL','INVALID_TYPE_FORMAT','claims','structured string claims')
    if errors: return errors
    if response['source'] != fixture.reference or response['provenance'] != 'FIXED_SIMULATION_TEXT_V1':
        issue('FACTUAL','SOURCE_MISMATCH','source/provenance',fixture.reference)
    for key, expected in facts.items():
        found=response['facts'][key]
        same = Decimal(found)==Decimal(expected) if key in money or key=='expected_annual_return' else found==expected
        if not same:issue('FACTUAL','FACT_MISMATCH','facts.'+key,expected,found)
    for left, right in fixture.equal_fields:
        if Decimal(response['facts'][left]) != Decimal(response['facts'][right]):
            issue('FACTUAL','CONTRACT_INVARIANT_VIOLATION',f'facts.{left}/facts.{right}',
                facts[left]+' = '+facts[right], response['facts'][left]+' / '+response['facts'][right])
    for index, claim in enumerate(claims):
        field, relation, found=claim['field'],claim['relation'],claim['value']
        path=f'claims[{index}].{field}'
        if field not in facts or (relation != 'EQUAL' and (field,relation) != fixture.positive_claim):
            issue('UNSUPPORTED','CLAIM_UNSUPPORTED',path,None,found);continue
        expected=facts[field]
        if relation != 'EQUAL':
            if (field,relation)==fixture.positive_claim and Decimal(expected)>0:
                issue('FACTUAL','CLAIM_CONTRADICTION',path,expected,found)
            else:issue('UNSUPPORTED','CLAIM_UNSUPPORTED',path,None,found)
        elif found != expected:
            issue('FACTUAL','CLAIM_CONTRADICTION',path,expected,found)
    if response['explanation'] != allowed_explanation and not errors:
        issue('UNSUPPORTED','EXPLANATION_UNSUPPORTED','explanation')
    return errors
