// ============================================
// ADMIN MODALS - Gestion des modales
// ============================================

(function() {
    'use strict';

    // Initialisation des modales au chargement
    document.addEventListener('DOMContentLoaded', function() {
        initDetailsModal();
        initHistoryModal();
        initValidationSweetAlert();
        initRefuseSweetAlert();
    });

    // ========== DETAILS MODAL ==========
    function initDetailsModal() {
        const detailsModal = document.getElementById('detailsModal');
        const detailsBackdrop = document.getElementById('detailsBackdrop');
        const closeDetailsBtn = document.getElementById('closeDetailsBtn');
        const detailButtons = document.querySelectorAll('.open-details-btn');

        if (!detailsModal) return;

        // Ouvrir modal avec les données
        detailButtons.forEach(btn => {
            btn.addEventListener('click', function() {
                document.getElementById('dReservationId').textContent = '#' + this.dataset.id;
                document.getElementById('dStatus').textContent = this.dataset.status;
                document.getElementById('dUser').textContent = this.dataset.user;
                document.getElementById('dEmail').textContent = this.dataset.email;
                document.getElementById('dPhone').textContent = this.dataset.phone;
                document.getElementById('dAddress').textContent = this.dataset.address;
                document.getElementById('dCar').textContent = this.dataset.car;
                document.getElementById('dCarMeta').textContent = this.dataset.category + ' / ' + this.dataset.fuel;
                document.getElementById('dStart').textContent = this.dataset.start;
                document.getElementById('dEnd').textContent = this.dataset.end;
                document.getElementById('dTotal').textContent = this.dataset.total + ' DH';
                
                detailsModal.classList.add('active');
                document.body.style.overflow = 'hidden';
            });
        });

        // Fermer modal
        const closeModal = () => {
            detailsModal.classList.remove('active');
            document.body.style.overflow = '';
        };

        if (closeDetailsBtn) closeDetailsBtn.addEventListener('click', closeModal);
        if (detailsBackdrop) detailsBackdrop.addEventListener('click', closeModal);
    }

    // ========== HISTORY MODAL ==========
    function initHistoryModal() {
        const historyModal = document.getElementById('historyModal');
        const openHistoryBtn = document.getElementById('openHistoryBtn');
        const closeHistoryBtn = document.getElementById('closeHistoryBtn');
        const historyBackdrop = document.getElementById('historyBackdrop');

        if (!historyModal || !openHistoryBtn) return;

        openHistoryBtn.addEventListener('click', () => {
            historyModal.classList.add('active');
            document.body.style.overflow = 'hidden';
        });

        const closeModal = () => {
            historyModal.classList.remove('active');
            document.body.style.overflow = '';
        };

        if (closeHistoryBtn) closeHistoryBtn.addEventListener('click', closeModal);
        if (historyBackdrop) historyBackdrop.addEventListener('click', closeModal);
    }

    // ========== VALIDATION SWEETALERT (avec alerte permis non vérifié) ==========
    function initValidationSweetAlert() {
        document.querySelectorAll('.validate-form').forEach(form => {
            form.addEventListener('submit', function(e) {
                e.preventDefault();
                const licenseVerified = form.dataset.licenseVerified === '1';
                const clientName = form.dataset.clientName || 'ce client';
                Swal.fire({
                    title: licenseVerified ? 'Valider cette réservation ?' : 'Attention : permis non vérifié !',
                    text: licenseVerified
                        ? 'Le permis du client est vérifié. Confirmer cette réservation ?'
                        : `Le permis de conduire de ${clientName} n'est pas encore vérifié. Voulez-vous tout de même valider cette réservation ?`,
                    icon: licenseVerified ? 'question' : 'warning',
                    showCancelButton: true,
                    confirmButtonColor: licenseVerified ? '#15803d' : '#d97706',
                    cancelButtonColor: '#6b7280',
                    confirmButtonText: 'Oui, valider',
                    cancelButtonText: 'Annuler',
                    background: '#ffffff',
                }).then((result) => {
                    if (result.isConfirmed) {
                        form.submit();
                    }
                });
            });
        });
    }

    // ========== REFUSE SWEETALERT ==========
    function initRefuseSweetAlert() {
        document.querySelectorAll('.refuse-form').forEach(form => {
            const refuseBtn = form.querySelector('.refuse-btn');
            if (refuseBtn) {
                refuseBtn.addEventListener('click', function() {
                    Swal.fire({
                        title: 'Refuser cette réservation ?',
                        input: 'textarea',
                        inputLabel: 'Motif du refus',
                        inputPlaceholder: 'Expliquez la raison du refus...',
                        icon: 'warning',
                        showCancelButton: true,
                        confirmButtonColor: '#b91c1c',
                        cancelButtonColor: '#6b7280',
                        confirmButtonText: 'Oui, refuser',
                        cancelButtonText: 'Annuler',
                        background: '#ffffff',
                        borderRadius: '16px',
                        inputAttributes: {
                            'aria-label': 'Motif du refus'
                        }
                    }).then((result) => {
                        if (result.isConfirmed && result.value) {
                            const motifInput = document.createElement('input');
                            motifInput.type = 'hidden';
                            motifInput.name = 'motif';
                            motifInput.value = result.value;
                            form.appendChild(motifInput);
                            form.submit();
                        } else if (result.isConfirmed && !result.value) {
                            Swal.fire({
                                title: 'Motif requis',
                                text: 'Veuillez saisir un motif pour justifier le refus.',
                                icon: 'error',
                                confirmButtonColor: '#b91c1c',
                                background: '#ffffff',
                                borderRadius: '16px'
                            });
                        }
                    });
                });
            }
        });
    }

    // ========== FERMER AVEC ECHAP ==========
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            const modals = document.querySelectorAll('.admin-modal.active');
            modals.forEach(modal => {
                modal.classList.remove('active');
                document.body.style.overflow = '';
            });
        }
    });

})();