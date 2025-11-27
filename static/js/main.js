// small JS helpers can go here
document.addEventListener('DOMContentLoaded', function(){
  // focus first input on auth pages
  const input = document.querySelector('.auth-card input');
  if(input) input.focus();
});

window.filterRequests = function(button, status){
  const section = button.closest('.requests-section') || document;
  const rows = section.querySelectorAll('.request-row');
  const buttons = section.querySelectorAll('.section-actions .btn');

  buttons.forEach(btn => btn.classList.remove('active'));
  if(button) {
    button.classList.add('active');
  }

  rows.forEach(row => {
    if(!status || status === 'all' || row.dataset.status === status){
      row.style.display = '';
    } else {
      row.style.display = 'none';
    }
  });
};