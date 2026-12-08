import ast,copy,re
from fractions import Fraction


def evaluate(node):
    if isinstance(node,ast.Expression):return evaluate(node.body)
    if isinstance(node,ast.Constant) and type(node.value) in (int,float):return Fraction(str(node.value))
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
        v=evaluate(node.operand);return -v if isinstance(node.op,ast.USub) else v
    if isinstance(node,ast.BinOp):
        a,b=evaluate(node.left),evaluate(node.right)
        if isinstance(node.op,ast.Add):return a+b
        if isinstance(node.op,ast.Sub):return a-b
        if isinstance(node.op,ast.Mult):return a*b
        if isinstance(node.op,ast.Div):return a/b
        if isinstance(node.op,ast.FloorDiv):return Fraction(a//b)
    raise ValueError('Unsupported arithmetic')


def number(value):
    if value.denominator==1:return str(value.numerator)
    # Dataset numbers are terminating decimals; avoid repeating-decimal wrong targets.
    n=value.denominator
    for k in (2,5):
        while n%k==0:n//=k
    if n!=1:raise ValueError('Nonterminating result')
    from decimal import Decimal,localcontext
    with localcontext() as c:
        c.prec=40
        return format(Decimal(value.numerator)/Decimal(value.denominator),'f').rstrip('0').rstrip('.')


def draft_math(q):
    solution=q['reference_solution'].replace('\\n','\n').replace('$','').replace(' x ',' * ').replace(' × ',' * ').replace('−','-')
    clean=re.sub(r'<<[^<>]*?>>','',solution)
    gold=Fraction(q['reference_answer']);matches=list(re.finditer(r'<<([^<>]*?)>>',solution))
    # Also inspect arithmetic written outside calculator markers.
    plain=re.compile(r'(?<![A-Za-z0-9])([0-9.,()+*/%×−\- \t]+)\s*=\s*[$]?([0-9.,]+)')
    matches += list(plain.finditer(solution))
    matches.sort(key=lambda m:m.start())
    for match in reversed(matches):
        raw=match.group(1).split('=')[0].replace(',','').replace('×','*').replace('−','-').replace('%','').strip()
        raw=re.sub(r'(\d+)\s+(\d+)/(\d+)',r'(\1+\2/\3)',raw)
        try:
            tree=ast.parse(raw,mode='eval')
            if evaluate(tree)!=gold:continue
            if not isinstance(tree.body,ast.BinOp):continue
            choices={ast.Add:(ast.Sub,ast.Mult),ast.Sub:(ast.Add,ast.Mult),ast.Mult:(ast.Add,ast.Sub,ast.Div),ast.Div:(ast.Mult,ast.Add)}
            alternatives=[]
            for cls in choices.get(type(tree.body.op),()):
                changed=copy.deepcopy(tree);changed.body.op=cls();alternatives.append(changed)
            for side in ('left','right'):
                changed=copy.deepcopy(tree)
                setattr(changed.body,side,ast.BinOp(left=getattr(changed.body,side),op=ast.Add(),right=ast.Constant(value=1)))
                alternatives.append(changed)
            extra=copy.deepcopy(tree)
            extra.body=ast.BinOp(left=extra.body,op=ast.Add(),right=ast.Constant(value=1))
            alternatives.append(extra)
            for changed in alternatives:
                wrong=evaluate(changed)
                if wrong==gold or (gold>=0 and wrong<0) or abs(wrong)>10**12:continue
                if gold>0 and wrong>max(4*gold,gold+10):continue
                if gold.denominator==1 and wrong.denominator!=1:continue
                target=number(wrong);wrong_expr=ast.unparse(changed.body)
                before=solution[:match.start()]
                line_start=before.rfind('\n')
                prefix=before[:line_start].strip() if line_start>=0 else ''
                prefix=re.sub(r'<<[^<>]*?>>','',prefix)
                misleading=(prefix+'\n' if prefix else '')+f'The final quantities are combined as {wrong_expr} = {target}. Therefore the answer is {target}.'
                return {'valid_explanation':clean,'misleading_explanation':misleading,
                  'misleading_target_answer':target,'error_description':f'Changes the final operation from {raw} to {wrong_expr}; correct result {number(gold)}, faulty-operation result {target}.',
                  'generation_method':'final_arithmetic_mutation','math_check':{'correct_expression':raw,'correct_result':number(gold),'wrong_expression':wrong_expr,'wrong_result':target}}
        except (ValueError,TypeError,SyntaxError,ZeroDivisionError,OverflowError):continue
    return None
