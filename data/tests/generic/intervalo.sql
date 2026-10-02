{# Falha para valores fora de [minimo, maximo]; qualquer limite pode ser omitido. NULL passa. #}
{% test intervalo(model, column_name, minimo=none, maximo=none) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} is not null
  and (
      false
      {%- if minimo is not none %} or {{ column_name }} < {{ minimo }}{% endif %}
      {%- if maximo is not none %} or {{ column_name }} > {{ maximo }}{% endif %}
  )
{% endtest %}
